# MediaPipe Pose Landmarker (vendored)

Served from this directory so that the camera mode makes no request to a CDN or model hub.
All files are copies of the upstream files, and `vision_bundle.mjs` has one change (below). `LICENSE` and `NOTICE` come with
the npm package.

| File | Source | Size | SHA-256 |
|---|---|---|---|
| `vision_bundle.mjs` | npm `@mediapipe/tasks-vision@1.5.0`, **modified** (see below) | 168 KB | `334b11341aaf47d2b2e7a321216368afd0e345ec3909d2bf1e4cfc23f04194e4` (upstream: `841243fae6e875aabc14ee1578edb8ca3eb718aaa2914685dedb9ad198a5e43e`) |
| `vision_wasm_internal.js` | npm `@mediapipe/tasks-vision@1.5.0`, `wasm/` | 345 KB | `67b4ad679449712b3711f2979a580f893980e05e6ccec74c89149094387ed8b4` |
| `vision_wasm_internal.wasm` | npm `@mediapipe/tasks-vision@1.5.0`, `wasm/` | 13.8 MB (2.6 MB with Brotli) | `19a52123f13011bc106556d5c40f5deda922e01220ebb9acca9b2c7292bd0122` |
| `pose_landmarker_lite.task` | `https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task` | 5.8 MB | `59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a` |
| `LICENSE` | npm package (Apache License 2.0) | | `8707eef0533987efc5b155d64761eeb6e20793f50b9bd1a68dad1cf4719d0ed8` |
| `NOTICE` | npm package (third-party notices) | 1.4 MB | `44210917e6f97ec62d50fdf5910325779fa61b3007cbeaf688476ebeffd043db` |

Licences: the MediaPipe library is Apache-2.0 (`LICENSE`, `NOTICE`). The model is BlazePose GHUM 3D
(lite), "Licensed under Apache License, Version 2.0" per its model card
(<https://storage.googleapis.com/mediapipe-assets/Model%20Card%20BlazePose%20GHUM%203D.pdf>).
The card lists its limits: one person, within about 4 m of the camera, head in view; depth is
approximate.

`FilesetResolver.forVisionTasks(base)` is always called with this directory as `base`. Called without
an argument it would fetch the WASM from gstatic.com, which the demo never does.

## The one modification: usage logging disabled

Version 1.5.0 of the library sends usage statistics (task name, running mode, inference counts and
latencies, with an API key) as a protobuf POST to `https://odml.pa.googleapis.com/v1/log`, about a
second after the model loads and then every 60 s. There is no option to turn this off. It sends no
image data, but it is still a request to Google from the visitor's browser, which this site promises
not to make. `vision_bundle.mjs` is therefore changed in one place, marked by a comment on its first line:

```
- flush(t,e){if(this.error)e?.("net-send-failed");...
+ flush(t,e){this.j=[];t?.();return;if(this.error)e?.("net-send-failed");...
```

The logger's queue is dropped and nothing is sent. The demo page also sets a Content-Security-Policy with
`connect-src 'self'`, so the browser would block such a request even without the patch. When you update the
library, apply the same patch again and check with the headless camera test that no request leaves the site.

Check the files with `make vendor-check`.
