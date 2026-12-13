import pathlib, subprocess, sys
worktree=pathlib.Path(sys.argv[1])
output=pathlib.Path(sys.argv[2])
host=worktree/'crates/larp-gpu/src/host.rs'
source=host.read_text(encoding='utf-8')
start=source.index('fn copy_spans(places:')
end=source.index('\n#[cfg(test)]',start)
output.joinpath('planner_extraido.rs').write_text(source[start:end]+'\n',encoding='utf-8')
copy=host.with_name('host').joinpath('copy_stream.rs').read_text(encoding='utf-8')
copy=copy.split('\n#[cfg(test)]',1)[0]
output.joinpath('stream_extraido.rs').write_text('\n'.join(line for line in copy.splitlines() if not line.startswith('//!'))+'\n',encoding='utf-8')

