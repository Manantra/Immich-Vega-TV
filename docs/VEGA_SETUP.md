# Vega integration: offline prototype

The repository contains application code and a script for generating the official native Vega project. It does not contain a generated SDK project or a built VPKG yet.

## Build with Vega SDK 2.0

Install [Vega SDK 2.0](https://developer.amazon.com/docs/vega/2.0/) and select the installed 2.0.x SDK using the CLI. Configure access to the Amazon package registry according to the SDK instructions. Then, from the repository root:

    bash scripts/prepare-vega.sh
    cd .vega-local/ImmichVegaTV
    npm install
    npm run build:app

The script generates the official React Native 0.83 helloWorld template, preserves its app registration, replaces its App.tsx default export with our component and updates the OS version manifest. It refuses to overwrite an existing project. Generated files are ignored by Git. Check the original template, manifest and dependencies before building. The package ID is provisional (com.manantra.immichvegatv). The current target and minimum OS are 2.0; older devices are not yet supported.

See [Amazon's build guide](https://developer.amazon.com/docs/vega/2.0/build-an-app). Use Vega Studio to launch the virtual device and run the generated project. The VPKG architecture must match the target device.

## First smoke test

Open offline demo, select Demo landscapes, select each synthetic image, check Back navigation and the visible focus indicator. Verify there are no network requests from the demo transport. Test directional navigation, loading/error states, font size and display scaling.

## Release-blocking security checks

Live server login is deliberately disabled in the application. React Native's documented fetch limitations include redirect:manual and credentials:omit; redirect:error and credential isolation must be proven on the actual Vega transport before enabling live access. A response-level redirected check is not sufficient to prevent secret disclosure.

Use two controlled HTTPS test origins and an expendable dummy key, never production keys. Test 301, 302, 303, 307 and 308 for GET and POST, including cross-origin and HTTPS-to-HTTP redirects. The destination must not receive the API key. Verify cookie isolation, TLS errors and timeouts. If native fetch cannot enforce the policy, implement a verified alternative transport before enabling login. See [networking reference](https://developer.amazon.com/docs/react-native-vega/0.83/network).

The core API client targets Immich v2/v3 with mocked tests only. Validate required scoped read permissions, shared albums, pagination, preview formats and supported versions against a disposable Immich instance before any release.

## Automated tests

    node --experimental-transform-types --test tests/*.test.ts

The tests run without the Vega SDK and without network access. The native SDK build, render and real-device testing remain pending.
