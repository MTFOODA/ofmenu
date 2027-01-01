import 'package:flutter/foundation.dart';
import 'package:supabase_flutter/supabase_flutter.dart';
import 'package:uuid/uuid.dart';

import '../domain/catalog.dart';
import '../domain/repository.dart';
import 'protocol.dart' if (dart.library.io) 'protocol_io.dart';

class SupabaseRepository implements Repository {
  final SupabaseClient client;
  SupabaseRepository(this.client);
  @override
  String? get userId => client.auth.currentUser?.id;
  @override
  String get email => client.auth.currentUser?.email ?? '';
  @override
  Stream<String?> get sessions =>
      client.auth.onAuthStateChange.map((e) => e.session?.user.id).distinct();
  @override
  Future<void> signIn(String username, String password) async {
    final response = await client.functions.invoke(
      'username-login',
      body: {'username': username, 'password': password},
    );
    await client.auth.setSession(response.data['refresh_token']);
  }

  @override
  Future<bool> register(
    String email,
    String password,
    String name,
    String phone,
    String username,
  ) async {
    final r = await client.auth.signUp(
      email: email,
      password: password,
      data: {'username': username, 'name': name, 'phone': phone},
      emailRedirectTo: kIsWeb ? Uri.base.origin : null,
    );
    return r.session != null;
  }

  @override
  bool get googleEnabled =>
      const bool.fromEnvironment('GOOGLE_AUTH', defaultValue: true);
  @override
  bool get linked =>
      client.auth.currentUser?.identities?.any((e) => e.provider == 'google') ??
      false;
  @override
  Future<void> linkGoogle() async {
    await prepareCallback();
    await client.auth.linkIdentity(
      OAuthProvider.google,
      redirectTo: kIsWeb
          ? Uri.base.origin
          : 'com.mtfooda.ofmenu://login-callback',
    );
  }

  @override
  Future<void> google() async {
    await prepareCallback();
    await client.auth.signInWithOAuth(
      OAuthProvider.google,
      redirectTo: kIsWeb
          ? Uri.base.origin
          : 'com.mtfooda.ofmenu://login-callback',
    );
  }

  @override
  Future<void> signOut() async {
    try {
      await command('sign_out', {}).timeout(const Duration(seconds: 5));
    } catch (_) {
      // Lost connections end at the server's last confirmed heartbeat.
    } finally {
      await client.auth.signOut(scope: SignOutScope.local);
    }
  }

  @override
  Future<void> password(String next) async {
    await client.auth.updateUser(UserAttributes(password: next));
  }

  @override
  Future<Catalog> load(
    String? restaurant,
    String? branch, {
    String? day,
  }) async => Catalog(
    await command('load', {'rid': restaurant, 'bid': branch, 'day': day}),
  );
  @override
  Future<Data> command(String action, Data input) async =>
      await client.rpc('ofmenu_api', params: {'op': action, 'p': input});
  @override
  Future<String> upload(
    String restaurant,
    String extension,
    Uint8List bytes,
  ) async {
    final bucket = client.storage.from('menu-images');
    final path = '$restaurant/${const Uuid().v4()}.$extension';
    await bucket.uploadBinary(
      path,
      bytes,
      fileOptions: FileOptions(
        contentType: 'image/${extension == 'jpg' ? 'jpeg' : extension}',
      ),
    );
    return bucket.getPublicUrl(path);
  }
}
