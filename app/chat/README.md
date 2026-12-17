# CardioCite chat

Run from this directory on Linux with Node.js 22 and npm.

```sh
npm ci
npm run build
npm test
```

The build writes the browser bundle, CSS and third-party notices to the adjacent web directory. The application server serves those files and the JSON API on the same origin. The tests use simulated responses and media devices. They require no credentials.

The UI offers page search when the server reports `search_only`. The open example presents questions about electrical storm and ventricular arrhythmias. The supplied server disables calls. Video controls require an explicit `video_enabled` capability and a compatible server-side video integration.

This distribution uses local SVG artwork. Replace the self-hosting information in [About](../web/imprint.html) and [Privacy](../web/privacy.html) with details of your own deployment before making it public. The [AI Elements license](elements/LICENSE) and [upstream revision](elements/REVISION) accompany the adapted UI components.
