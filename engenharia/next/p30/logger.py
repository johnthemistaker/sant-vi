from port import *
def edit(path, *pairs):
 p=Path(path)
 s=p.read_text()
 for a,b in pairs:
  assert s.count(a)==1,(path,a)
  s=s.replace(a,b)
 write(p,s)
log=Path('crates/larp-core/src/logging.rs')
write(log,show('v0.7.6',log))
lib=Path('crates/larp-core/src/lib.rs')
s=show('v0.7.6',lib)
write(lib,lib.read_text()+'\n'+s[s.index('/// Temporary test directory.'):])
p=Path('crates/larp-loader/src/threads.rs')
write(p,show('3f1f5ef0',p))
edit('crates/larp-loader/src/crash.rs',('            print(info);','            larp_core::logging::flush();'),('                title_output()\n            ));','                title_output()\n            ));\n            print(info);'),('pub fn log_crash(text: &str) {','pub fn log_crash(text: &str) {\n    use std::io::Write;\n    larp_core::logging::flush();'),('    eprint!("{text}");\n    append_to_log(&text);','    append_to_log(&text);\n    let _ = std::io::stderr().write_all(text.as_bytes());'),('pub unsafe fn report_unhandled(info: *const EXCEPTION_POINTERS) {','pub unsafe fn report_unhandled(info: *const EXCEPTION_POINTERS) {\n    larp_core::logging::wait_drained_lockfree(150);'))
p=Path('apps/larp/src/main.rs')
s=show('3f1f5ef0',p)
edit(p,('    larp_core::logging::init();\n',s[s.index('    larp_core::logging::init();'):s.index('    // The baseline launcher')]),('let cli = Cli::parse();','''let cli = Cli::try_parse().unwrap_or_else(|error| {
        larp_core::logging::flush();
        error.exit()
    });'''),('std::process::exit(larp_hle::nvprofile::command_args(&["--mb".to_owned(), mb.to_string()]))','''let status = larp_hle::nvprofile::command_args(&["--mb".to_owned(), mb.to_string()]);
            larp_core::logging::flush();
            std::process::exit(status)'''))
edit('crates/larp-hle/src/modules/kernel.rs',('        super::gameinput::shutdown();\n    }\n    host::terminate_process', '        super::gameinput::shutdown();\n        larp_core::logging::shutdown();\n    }\n    host::terminate_process'))
edit('crates/larp-hle/src/modules/lifecycle.rs',('    larp_gpu::pipeline::save_pipeline_cache();','    larp_gpu::pipeline::save_pipeline_cache();\n    larp_core::logging::shutdown();'))
