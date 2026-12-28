# Product films

The [v13.4 introduction](../showcase/Release-Intelligence-v13-intro.mp4) covers both Java cases in 30 seconds. The [scene transcript](../showcase/Release-Intelligence-v13-intro.md) is also available as plain text in the launch kit. [Build instructions](../showcase/README.md) describe the local render and frame checks.

## Earlier walkthroughs

The [v12.9 film](../showcase/Release-Intelligence-v12.9.mp4) and [descriptive transcript](../showcase/Release-Intelligence-v12.9.md) connect the payment rule to separate experiments and show a Java build that missed the due date. The silent 1080p film runs for two minutes. With the seeded dashboard running, use `RI_WEB_PORT=3000 node scripts/signature-film.cjs` with the actual port. This replaces the film, transcript and cover. The script checks all 2,880 decoded frames. Database wait times can vary. Rebuild the candidate after recording.

[Previous v12.4 film](../showcase/Release-Intelligence-v12.4.mp4) · [Earlier transcript](../showcase/Release-Intelligence-v12.4.md)

The earlier [v12 film](../showcase/Release-Intelligence-v12.mp4) and [transcript](../showcase/Release-Intelligence-v12.md) document an earlier review.

## Historical films

The [v10 investigation](../showcase/Release-Intelligence-v10.mp4), the [v8 incident film](../showcase/Release-Intelligence-v8.mp4) and all transcripts ship in the main distribution. Seven older videos live in a separate local archive. No remote download or upload is implied. The source-only checks compare archived references with the pinned [inventory](../evaluation/v8.4/media.json). An inventory match alone cannot verify the video bytes.

To verify a supplied copy, run `.venv/bin/python -m scripts.media --verify PATH_TO_ZIP`. This reads each entry and checks the exact names, sizes and SHA-256 digests without extracting any files. To rebuild the archive from the seven original paths below, run `.venv/bin/python -m scripts.media --build`. The ignored output is `.local/releases/Release-Intelligence-historical-media.zip`. The primary package rejects a detached video even if it is force-added.

## Release-Intelligence-60s

[Transcript](../showcase/Release-Intelligence-60s.md) · `showcase/Release-Intelligence-60s.mp4` · 1,690,951 bytes

SHA-256 `66de75d9fb76e24db48ffc5e547258309e5d7c9737988fe35821cf0d8f64169e`

## Release-Intelligence-v2

[Transcript](../showcase/Release-Intelligence-v2.md) · `showcase/Release-Intelligence-v2.mp4` · 4,674,906 bytes

SHA-256 `d10973c208bbc1e48ed5c125666e2266022484ade75f531ab8854332ecdd069d`

## Release-Intelligence-v4.1

[Transcript](../showcase/Release-Intelligence-v4.1.md) · `showcase/Release-Intelligence-v4.1.mp4` · 9,155,405 bytes

SHA-256 `d13be37547692e08ff56742fcdc26ed8a92f3ec30024d2b46bd6f2266341a772`

## Release-Intelligence-v4

[Transcript](../showcase/Release-Intelligence-v4.md) · `showcase/Release-Intelligence-v4.mp4` · 8,942,511 bytes

SHA-256 `2d1ee8a8bd3a0c679691039ad36b590c342ea79dcc7510cd449070855dc9c1ab`

## Release-Intelligence-v5-rc2

[Transcript](../showcase/Release-Intelligence-v5-rc2.md) · `showcase/Release-Intelligence-v5-rc2.mp4` · 8,297,138 bytes

SHA-256 `5744ddbee42456c5e4102d4ce6c37aef39e3e08cee85d2227f5b87cda94b1382`

## Release-Intelligence-v5

[Transcript](../showcase/Release-Intelligence-v5.md) · `showcase/Release-Intelligence-v5.mp4` · 8,249,474 bytes

SHA-256 `b552719e399fc05e7f6a5dc448e11b5ef33abf4bd5f3b8ab3801fa94fb866376`

## Release-Intelligence

[Transcript](../showcase/Release-Intelligence.md) · `showcase/Release-Intelligence.mp4` · 6,964,610 bytes

SHA-256 `289b51c866d93e76ce3ed32aacdc401f47fd7f88955fa4c8d98cc619c9c0d4ec`

