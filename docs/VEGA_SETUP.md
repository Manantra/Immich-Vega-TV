# Vega integration: first photo prototype

This branch contains application source, not a generated native Vega project or VPKG. Run the official SDK 2.0 on a supported developer machine before attempting a device build.

1. Install the [Vega SDK](https://developer.amazon.com/docs/vega/2.0/) and check the official [build instructions](https://developer.amazon.com/docs/vega/2.0/build-an-app).
2. Generate the native template in a separate directory, e.g.:

       vega project generate --template helloWorld --name ImmichVegaTV --packageId com.manantra.immichvegatv --outputDir ImmichVegaTV

   The package identifier is provisional. Check branding and ownership before distribution.
3. Copy the repository's src directory into the generated project. Point the generated template's root React component at the default export of src/ImmichApp.tsx, preserving its platform registration and manifest. Install dependencies according to the generated project's instructions.
4. Use the SDK's build tools (see CLI documentation) and run on the Vega Virtual Device.
5. Check network permissions, URL and Fetch behavior, request timeouts, redirects, TV focus and back navigation, text input and rendering of a data URI. Do not distribute until cross-origin redirects are proven not to forward the API key.

## API behavior

The v2 path reads embedded album assets. The v3 path uses metadata search because the embedded list was removed ([official migration guide](https://immich.app/blog/v3-migration)). The app currently shows photo filenames and a thumbnail-sized preview, not a gallery grid or a production image viewer. Shared album enumeration, server compatibility and pagination still require live tests. Test with disposable accounts and synthetic photos.

Start with a current HTTPS Immich 3.x server. Use a scoped key, not an administrative or full-access key. Check the exact read/search/view permissions against the installed version. HTTP and credential persistence are intentionally disabled for the prototype. The key stays in memory; no credentials appear in image URLs, logs or source files. Redirect prevention and transport policy still require platform testing.

## Unit tests

With Node.js 22.18+ (or 24), in the repository root:

    node --experimental-transform-types --test tests/client.test.ts

These tests use mocked responses and do not establish device or live-server compatibility. Production work includes full-resolution playback, bounded image loading, focus restoration, secure storage, and localized UI.
