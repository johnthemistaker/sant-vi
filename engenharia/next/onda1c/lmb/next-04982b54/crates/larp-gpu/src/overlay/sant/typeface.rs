//! Grayscale coverage only. No window DC, subpixel colour, display I/O or font files.
//! Cache masks on the drawing thread, never native handles across calls.
use std::cell::RefCell;
use std::collections::HashMap;

pub(super) struct Glyph {
    pub advance: i32,
    pub x: i32,
    pub y: i32,
    pub stride: usize,
    pub mask: Vec<u8>,
}
type Masks = HashMap<(i32, bool, bool, char), Glyph>;
thread_local! {
    static MASKS: RefCell<Masks> = RefCell::new(Masks::new());
}

pub(super) struct Face<'a> {
    pub(super) mono: bool,
    cache: &'a mut Masks,
    #[cfg(windows)]
    native: Option<win::Font>,
}

pub(super) fn draw<T>(run: impl FnOnce(&mut Face<'_>) -> T) -> T {
    MASKS.with_borrow_mut(|cache| {
        if cache.len() > 3072 {
            cache.clear();
        }
        run(&mut Face {
            mono: false,
            cache,
            #[cfg(windows)]
            native: None,
        })
    })
}

impl Face<'_> {
    pub fn get(&mut self, size: i32, bold: bool, c: char) -> &Glyph {
        self.cache
            .entry((size, bold, self.mono, c))
            .or_insert_with(|| {
                #[cfg(windows)]
                {
                    if self.native.as_ref().map(|f| f.style) != Some((size, bold, self.mono)) {
                        self.native = win::Font::new(size, bold, self.mono);
                    }
                    if let Some(g) = self.native.as_ref().and_then(|font| font.mask(c)) {
                        return g;
                    }
                }
                // The built-in face also keeps CPU-only non-Windows builds usable.
                let map = super::super::font::glyph(c);
                let h = size as usize;
                let stride = (h * 10 / 18).max(1);
                let mut mask = vec![0; stride * h];
                for (i, value) in mask.iter_mut().enumerate() {
                    if map[i / stride * 18 / h][i % stride * 10 / stride] {
                        *value = 64;
                    }
                }
                Glyph {
                    advance: stride as i32 + 1,
                    x: 0,
                    y: -size / 2,
                    stride,
                    mask,
                }
            })
    }
}

#[cfg(windows)]
mod win {
    use super::Glyph;
    use std::ffi::c_void;
    use std::ptr::null_mut;
    type Handle = *mut c_void;
    #[repr(C)]
    #[derive(Default)]
    struct Metrics {
        width: u32,
        height: u32,
        left: i32,
        top: i32,
        advance: i16,
        dy: i16,
    }
    // MAT2 consists of four Win32 FIXED values, each with the fraction first.
    const IDENTITY: [u32; 4] = [65536, 0, 0, 65536];
    #[link(name = "gdi32")]
    unsafe extern "system" {
        fn CreateCompatibleDC(source: Handle) -> Handle;
        fn DeleteDC(dc: Handle) -> i32;
        fn CreateFontW(
            height: i32,
            width: i32,
            angle: i32,
            orientation: i32,
            weight: i32,
            italic: u32,
            underline: u32,
            strike: u32,
            charset: u32,
            precision: u32,
            clip: u32,
            quality: u32,
            pitch: u32,
            face: *const u16,
        ) -> Handle;
        fn SelectObject(dc: Handle, object: Handle) -> Handle;
        fn DeleteObject(object: Handle) -> i32;
        fn GetGlyphOutlineW(
            dc: Handle,
            code: u32,
            format: u32,
            metrics: *mut Metrics,
            bytes: u32,
            data: *mut u8,
            transform: *const [u32; 4],
        ) -> u32;
    }

    pub(super) struct Font {
        pub style: (i32, bool, bool),
        dc: Handle,
        font: Handle,
        old: Handle,
    }

    impl Font {
        pub fn new(size: i32, bold: bool, mono: bool) -> Option<Self> {
            let name: Vec<_> = (if mono { "Consolas\0" } else { "Segoe UI\0" })
                .encode_utf16()
                .collect();
            // SAFETY: name is terminated; the DC and font are private to this call's
            // thread. Drop restores the previous font before either handle is freed.
            unsafe {
                let mut out = Self {
                    style: (size, bold, mono),
                    dc: CreateCompatibleDC(null_mut()),
                    font: null_mut(),
                    old: null_mut(),
                };
                if out.dc.is_null() {
                    return None;
                }
                out.font = CreateFontW(
                    -size * 3,
                    0,
                    0,
                    0,
                    if bold { 600 } else { 400 },
                    0,
                    0,
                    0,
                    1,
                    4,
                    0,
                    4,
                    0,
                    name.as_ptr(),
                );
                if out.font.is_null() {
                    return None;
                }
                out.old = SelectObject(out.dc, out.font);
                (!out.old.is_null()).then_some(out)
            }
        }
        pub fn mask(&self, c: char) -> Option<Glyph> {
            if c as u32 > 0xffff {
                return None;
            }
            let mut m = Metrics::default();
            const GRAY8: u32 = 6 | 0x100; // Unhinted outlines at 3x.
            // SAFETY: the first query asks for length only. The second receives
            // exactly that many writable bytes, rows padded to DWORD boundaries.
            let n = unsafe {
                GetGlyphOutlineW(self.dc, c as u32, GRAY8, &mut m, 0, null_mut(), &IDENTITY)
            };
            if n > 1024 * 1024 {
                return None;
            }
            let mut mask = vec![0; n as usize];
            if n != 0
                && unsafe {
                    GetGlyphOutlineW(
                        self.dc,
                        c as u32,
                        GRAY8,
                        &mut m,
                        n,
                        mask.as_mut_ptr(),
                        &IDENTITY,
                    )
                } != n
            {
                return None;
            }
            // Integrate each 3×3 cell once on cache miss. At small sizes this
            // avoids the change of weight between adjacent GDI hinting strikes.
            let pitch = m.width.next_multiple_of(4).max(1) as usize;
            let stride = (m.width as usize).div_ceil(3).max(1);
            let mut smooth = Vec::with_capacity(stride * (m.height as usize).div_ceil(3));
            for rows in mask.chunks(pitch * 3) {
                for x in 0..stride {
                    let mut total = 0u32;
                    for row in rows.chunks(pitch) {
                        for &a in row.iter().skip(x * 3).take(3) {
                            total += u32::from(a);
                        }
                    }
                    smooth.push(((total + 4) / 9).min(64) as u8);
                }
            }
            Some(Glyph {
                advance: (i32::from(m.advance) + 1) / 3,
                x: (m.left + 1).div_euclid(3),
                y: (self.style.0 * 36 + 50) / 100 - (m.top + 1).div_euclid(3),
                stride,
                mask: smooth,
            })
        }
    }

    impl Drop for Font {
        fn drop(&mut self) {
            // SAFETY: these are the handles owned by Font::new, including
            // partially constructed instances when a system call failed.
            unsafe {
                if !self.old.is_null() {
                    SelectObject(self.dc, self.old);
                }
                if !self.font.is_null() {
                    DeleteObject(self.font);
                }
                if !self.dc.is_null() {
                    DeleteDC(self.dc);
                }
            }
        }
    }
}

#[cfg(all(windows, test))]
mod tests {
    use super::*;

    #[test]
    fn system_face_has_grayscale_coverage_and_proportional_advances() {
        draw(|face| {
            let g = face.get(21, false, 'ã');
            assert!(g.mask.iter().any(|&v| (1..64).contains(&v)));
            let narrow = face.get(21, false, 'i').advance;
            assert!(face.get(21, false, 'W').advance > narrow);
            assert!(face.get(15, true, ' ').advance > 0);
        });
    }
}
