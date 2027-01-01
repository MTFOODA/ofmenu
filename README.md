# OFMenu

[Open OFMenu](https://ofmenu.mtfooda.workers.dev) · [Google OAuth setup in Arabic](GOOGLE_OAUTH_AR.md)

Arabic and English restaurant ordering for Flutter Web, Android, iOS and Windows. The project uses Supabase Auth, PostgreSQL, Storage and a username sign-in Edge Function. No Flask or Node server is required to run Flutter.

## Application structure

- `lib/domain` contains pricing, cart rules, catalog filtering and the repository contract.
- `lib/application` contains Cubits for the session, preferences and basket. WorkspaceBloc processes commands and refreshes sequentially and polls every 15 seconds.
- `lib/data` implements the repository with Supabase. Flutter ships only the project URL and publishable key.
- `lib/presentation` contains role-specific navigation and responsive screens.
- `supabase/migrations` creates the private `ofmenu` schema, Auth triggers, reservation and checkout transactions, history tables and Storage policies. Tables use RLS with direct access restricted. The authenticated invoker RPC delegates to a private function which enforces account and tenant scope. The username lookup is reserved for the server.
- `supabase/functions/username-login` exchanges credentials for a session through Supabase Auth. Do not log requests or tokens.

## Run and verify

Use Flutter 3.47.7 and the committed lockfile.

```sh
flutter pub get
flutter analyze
flutter test
flutter run -d chrome
flutter build web --release --no-web-resources-cdn
flutter build windows --release
flutter build apk --release --split-per-abi
flutter build ios --release --no-codesign
```

Build Windows on a Windows host with the Visual Studio C++ desktop workload and plugin symlink support. Keep the entire Release directory together. Windows registers the OFMenu URL scheme for the current user when Google authorization starts. iOS needs macOS, Xcode and an Apple team for distribution. The iOS verification workflow builds without signing.

Android test packages use the local debug key by default. For distribution set `OFMENU_STORE_FILE`, `OFMENU_STORE_PASSWORD`, `OFMENU_KEY_ALIAS` and `OFMENU_KEY_PASSWORD` in the build environment before running `flutter build appbundle --release`. Never commit keystores.

The default build connects to the live project. For development supply both `--dart-define=SUPABASE_URL=...` and `--dart-define=SUPABASE_PUBLISHABLE_KEY=...` for a test project. Google OAuth may be hidden with `--dart-define=GOOGLE_AUTH=false`.

Run the SQL suite against a **disposable empty local PostgreSQL database** as a local user able to create roles. It creates Auth and Storage stand-ins, applies the migrations, exercises roles, order prices, reservations, state transitions and archives, then rolls back.

```sh
psql -X -v ON_ERROR_STOP=1 -d ofmenu_test -f supabase/tests/local.sql
```

## Operations

On a new Supabase project review and apply the migrations in order and deploy the username function. Keep email confirmations enabled. Provision the first platform administrator with a server-side invitation in `ofmenu.invitations` for their verified email and reserved lowercase username. Customers register once, confirm email and then use username and password. At first sign-in, each user must choose a different password. A database trigger observes the Auth update. Users then choose whether to link Google and can skip it. Account roles are assigned to existing verified users by authorized managers. The restaurant owner creates a branch, configures seating, adds categories and items, and sets VAT. Branch users manage availability and progress orders. The customer holds a seat for 15 minutes before checking out. Checkout checks prices again and releases occupied seats on completion or cancellation. The orders page shows the latest 200 accessible orders. Archiving preserves historical records.

Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` only in the trusted environment used for Supabase Auth configuration. Review `supabase config diff` before any push. Configure redirect URLs per environment. Do not put secrets in Flutter or web assets.

After testing, deploy the contents of `build/web` to the configured Cloudflare Worker with `npx wrangler deploy`. The public URL uses the Workers subdomain. Deployments are separate from Git pushes.
