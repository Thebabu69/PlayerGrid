# Architecture and ownership

Each behavior should have one owning module. Before adding a source or test
file, search for the responsibility in the existing owner and extend it when
that remains cohesive. A new file is appropriate for a distinct responsibility
or to split a module that has become too broad—not just to avoid editing an
existing file.

## Runtime ownership

| Area | Owning module | Responsibility |
| --- | --- | --- |
| Application bootstrap | `src/main.py` | Configure logging and start the Flet app. |
| Runtime diagnostics | `src/diagnostics.py` | Detect delays in the Python event loop. |
| Media sources | `src/media/backend.py` | Normalize/classify sources and provide growing-file duration fallback. |
| Direct downloads | `src/media/downloads.py` | Validate HLS VODs, choose names, and download direct media. |
| Stream inspection | `src/media/streams.py` | Parse and inspect HLS manifests and variants. |
| Recording | `src/media/recording.py` | FFmpeg remuxing, live recording, and rolling buffers. |
| Playback state | `src/player/session.py` | Own one player, its playback state, and progress watchdog. |
| Player controls | `src/player/controls.py` | Build and configure player control widgets. |
| Page orchestration | `src/ui/window.py` | Own the Flet page, global actions, and app lifecycle. |
| Player collection | `src/ui/grid.py` | Manage player membership, layout, and selection. |
| Player presentation | `src/ui/tile.py` | Render one player's tile, status, and overlays. |
| Preferences | `src/ui/storage.py` | Persist and restore grid/player settings. |
| Download UI | `src/ui/downloads.py` | Coordinate download user flow and progress UI. |
| Recording UI | `src/ui/recording.py` | Coordinate recording actions and status UI. |
| Layout controls | `src/ui/layout_options.py` | Expose grid layout options. |

## Moving or splitting a responsibility

When ownership needs to change, move the implementation and its callers in the
same change, then remove the old implementation. Do not leave two active
implementations or public entry points for the same behavior. Keep a forwarding
wrapper only when compatibility requires it, and document why it remains.

Tests should live with the existing test module for that behavior unless the
test file itself has distinct responsibilities. Update this ownership map when
adding or moving a runtime module. CI can verify the documented file tree and
run all discovered tests. A test also requires each runtime Python module to
appear exactly once in this ownership table; reviewers must still assess
semantic overlap.
