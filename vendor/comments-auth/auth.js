// AT Protocol sign-in and writes for comments. Bundled to templates/static/comments-auth.js (see README.md),
// which comments.js loads only when a reader signs in, posts, deletes or hides.
import {
  configureOAuth,
  createAuthorizationUrl,
  deleteStoredSession,
  finalizeAuthorization,
  getStoredSession,
  OAuthUserAgent,
  signOut as revoke,
} from "@atcute/oauth-browser-client";
import {
  CompositeDidDocumentResolver,
  LocalActorResolver,
  PlcDidDocumentResolver,
  WebDidDocumentResolver,
  XrpcHandleResolver,
} from "@atcute/identity-resolver";

const resolver = new LocalActorResolver({
  handleResolver: new XrpcHandleResolver({ serviceUrl: "https://public.api.bsky.app" }),
  didDocumentResolver: new CompositeDidDocumentResolver({
    methods: { plc: new PlcDidDocumentResolver(), web: new WebDidDocumentResolver() },
  }),
});

export class SignedOutError extends Error {}

// site is the published base URL; scope is every permission that signIn can ask for
export function configure(site, scope) {
  let clientId = `${site}/oauth-client-metadata.json`;
  let redirectUri = `${site}/comments-sign-in/`;
  if (location.hostname === "127.0.0.1") {
    // `pb serve` has the site at the root. AT Protocol allows this client id for development.
    redirectUri = `${location.origin}/comments-sign-in/`;
    clientId = `http://localhost?${new URLSearchParams({ redirect_uri: redirectUri, scope })}`;
  }
  configureOAuth({ metadata: { client_id: clientId, redirect_uri: redirectUri }, identityResolver: resolver });
}

// Leaves the page. scopeFor(did) picks the permissions to ask for.
export async function signIn(handle, scopeFor) {
  const { did } = await resolver.resolve(handle);
  const url = await createAuthorizationUrl({ target: { type: "account", identifier: did }, scope: scopeFor(did) });
  await new Promise((resolve) => setTimeout(resolve, 200)); // let the browser save the sign-in state
  location.assign(url);
}

// On the redirect page. Returns the DID that signed in.
export async function finish() {
  const params = new URLSearchParams(location.hash.slice(1));
  history.replaceState(null, "", location.pathname);
  const { session } = await finalizeAuthorization(params);
  return session.info.sub;
}

export async function signOut(did) {
  try {
    await revoke(did);
  } catch {
    deleteStoredSession(did);
  }
}

export async function call(did, method, body) {
  const session = getStoredSession(did);
  if (!session) throw new SignedOutError();
  const agent = new OAuthUserAgent(session);
  let response;
  try {
    response = await agent.handle(`/xrpc/${method}`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch (error) {
    if (error?.name === "TokenRefreshError") throw new SignedOutError();
    throw error;
  }
  if (response.status === 401) throw new SignedOutError();
  if (!response.ok) throw new Error(`${method} answered ${response.status}`);
  return response.json();
}
