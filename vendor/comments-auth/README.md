# comments-auth

Source of `templates/static/comments-auth.js`: AT Protocol sign-in for [comments](../../spec.md) (8.19). The bundle is
committed, so building a site needs no Node.js. It is not loaded from a CDN, because it holds the reader's session.

It contains [`@atcute/oauth-browser-client`](https://www.npmjs.com/package/@atcute/oauth-browser-client),
[`@atcute/identity-resolver`](https://www.npmjs.com/package/@atcute/identity-resolver) and their dependencies.
Versions are pinned in `package-lock.json`.

To change it, edit `auth.js` or the versions, then:

```bash
npm ci
npm run build
```
