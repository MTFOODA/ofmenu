# OFMenu

[Open OFMenu](https://ofmenu.mtfooda.workers.dev) · [Google OAuth setup in Arabic](GOOGLE_OAUTH_AR.md)

Arabic and English restaurant ordering for Flutter Web, Android, iOS and Windows. The project uses Supabase Auth, PostgreSQL, Storage and a username sign-in Edge Function. No Flask or Node server is required to run Flutter.

## Application structure

- `lib/domain` contains pricing, cart rules, catalog filtering and the repository contract.
- `lib/application` contains Cubits for the session, preferences and basket. WorkspaceBloc processes commands and refreshes sequentially and refreshes on Realtime signals with a 15-second polling fallback.
- `lib/data` implements the repository with Supabase. Flutter ships only the project URL and publishable key.
- `lib/presentation` contains role-specific navigation and responsive screens.
- `supabase/migrations` creates the private `ofmenu` schema, Auth triggers, reservation and checkout transactions, history tables and Storage policies. Tables use RLS with direct access restricted. The authenticated invoker RPC delegates to a private function which enforces account and tenant scope. The username lookup is reserved for the server.
- `supabase/functions/username-login` exchanges credentials for a session through Supabase Auth. Do not log requests or tokens.

## Run and verify

Use Flutter 3.47.7 and the committed lockfile.

### VS Code on a physical Android phone

Select the connected ARM64 phone in the Flutter status bar. The first launch profile, **OFMenu • Android ARM64 (light)**, also applies to Run above `main()` in `lib`. Its pre-launch tasks resolve locked dependencies from the local cache, build a release APK with unused icon glyphs removed and write Dart symbols to `build/symbols/android-arm64`. The launcher installs that APK. Run `flutter pub get` after checkout and dependency changes to populate the cache.

Use **Release (selected platform)** for other platforms or architectures. Choose **Debug (hot reload)** explicitly for breakpoints and hot reload.

### Command line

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

## Menu editor and manager dashboard

Choose Food or Drinks when creating a category. Use **Add item here** to preselect it. Select any of Small, Medium, Large and Extra large and set each price, or leave sizes off to use a single price. The lowest selected price is the display price. Only selected extras are shown to customers. Free extras cost zero. Categories determine which presets are suggested and custom extras remain editable.

Arabic and English labels accept letters and spaces in their own script. Numeric inputs normalize Arabic digits. Prices support two decimal places. Passwords, login IDs, email addresses, map links and free-form messages have their own input requirements.

The manager dashboard shows the restaurant summary even before a branch exists. Choose a date and branch to review order numbers grouped by status. Awaiting acceptance means pending. In progress includes accepted, preparing and ready for service. Completed and cancelled orders are separate. Branch staff control fulfillment.

## Menu photos

In **Edit menu**, create or edit an item and choose a still JPG, PNG or WebP file of up to 16 MiB and 52 megapixels. Preview **Still**, **Slow zoom** or **Steam** in the editor. Nothing uploads until the form passes validation and the manager selects Save.

The device resizes the image to at most 960 pixels on the long side and encodes one WebP of at most 256 KiB. Each restaurant uses a separate folder in the public `menu-images` bucket. The filename is derived from the encoded bytes so identical uploads reuse the object. A URL fragment records the selected effect. The menu plays it locally, stops it offscreen and honors reduced motion. Existing image links continue to work.

Only new uploads are converted. Replacing or removing an image updates the menu entry and preserves previous Storage objects, which may still be referenced by other items. A failed database save after a successful upload can leave an unreferenced file.

## Operations

On a new Supabase project review and apply the migrations in order and deploy the username function. Keep email confirmations enabled. Provision the first platform administrator with a server-side invitation in `ofmenu.invitations` for their verified email and reserved lowercase username. Customers register once, confirm email and then use username and password. At first sign-in, each user must choose a different password. A database trigger observes the Auth update. Users then choose whether to link Google and can skip it. A manager can assign a verified account or reserve an email and optional username. An invitation is a reservation, so share the registration instructions separately. The recipient signs up and confirms the matching email. Each customer sees the introduction once per account. Search finds restaurant names in either language. A single open branch goes straight to table selection. Multiple open branches show their addresses first. A customer must reserve an active table at the chosen branch before the API returns menu items. Chairs are for layout only. Checkout verifies the 15-minute reservation, branch, availability and prices. The table stays occupied until completion or cancellation.

The branch sets an estimated ready time at acceptance. Customers can follow the order through delivery and ask once after that time while the order is open. Only staff assigned to the branch can reply. The answer stays with the order. In-app alerts use Supabase Realtime on `public.ofmenu_order_signals`. RLS limits each account to its own timestamp. The app fetches order details through the scoped API. There are no device push notifications when the app is closed.

### Access by role

The API scopes each read and mutation independently of the Flutter navigation.

| Account | Access |
| --- | --- |
| Platform administrator | Restaurant names and status, manager usernames, activation and pending invitations. The dashboard counts distinct ordering accounts for each branch and each restaurant across all time. An account can count in several branches and only once in the restaurant total. |
| Restaurant manager | Own restaurant details, VAT, branches, product catalog, menu preview by branch, team roles, attendance and daily results. |
| Branch lead | Own branch preview, category and item availability, seating, employee accounts and orders. Existing branch accounts keep this role. |
| Branch employee | Own branch daily counts, orders, delay replies and status changes. |
| Customer | Active storefronts, reservations, ordering and personal order history. |

The branch queue includes all open orders and up to 200 closed orders. Daily reports count every order placed during the selected Cairo day, grouped by current status. Profit is completed sales excluding VAT minus the total daily cost entered by the manager for that branch. Missing costs leave profit blank. Enter zero only when there were no costs.

Attendance starts when a branch user opens an authenticated workspace. The client checks in every 15 seconds and records explicit sign-out. If updates stop for more than two minutes the interval ends at the last confirmed connection. Reports mark disconnections separately, split intervals at Cairo midnight and merge overlapping devices per employee. These durations measure connected time and cannot verify physical presence.

Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` only in the trusted environment used for Supabase Auth configuration. Review `supabase config diff` before any push. Configure redirect URLs per environment. Do not put secrets in Flutter or web assets.

After testing, deploy the contents of `build/web` to the configured Cloudflare Worker with `npx wrangler deploy`. The public URL uses the Workers subdomain. Deployments are separate from Git pushes.
