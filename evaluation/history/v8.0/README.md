# Measured v8.0 inputs

The [v8.0 record](../../v8.0/verification.json) fingerprints the original implementation and offline build. When a measured file changed for v8.4, v10, v12.4 or v13, its original bytes were retained under the same relative path with a final `.txt` suffix. This keeps the old code out of the live application and test collection. [Verification](../../../scripts/publication.py) compares each original against its recorded SHA-256. Unchanged files are checked at their current paths.

The historical source ZIP had SHA-256 `2307e37ff8a6c287afc22d982dffdb1526239ed17500aa9f78481fe2c78ce5de`. For the seven separately stored older films, see the [media inventory](../../../docs/MEDIA.md).
