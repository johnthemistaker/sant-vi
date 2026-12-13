exec(open('repair1.py',encoding='utf8').read().split("load('shadow')")[0])
load('mips')
x('        let new = g.hosted.moved(texture, size);','''        if size > COMPACT_MOST_BYTES - bytes {
            // Do not publish the destination or enqueue an over-budget copy.
            drop(texture);
            break;
        }
        let new = g.hosted.moved(texture, size);''')
save()
load('pipeline/make')
x("                    // Its blobs wait for room in the writers' queue; a\n                    // title thread's do not (`super::blobs::queue`).\n","")
save()
load('pipeline/blobs')
x('/// Called by each pipeline worker as it starts: its blobs wait up to\n/// [`ROOM_PATIENCE`] for room in the writers\' queue. Every other thread\n/// (the title\'s, making a pipeline a draw waits for) waits for none: with\n/// the queue full, its blob is not kept.','''/// Only the standalone pipeline baking mode may block on persistence.
/// Runtime workers can be promoted during creation and must never wait.''')
x('pub(crate) fn waits_for_room()', '#[allow(dead_code)]\npub(crate) fn waits_for_room()')
save()
