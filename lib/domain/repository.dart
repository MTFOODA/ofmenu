import 'menu_photo.dart';
import 'catalog.dart';

abstract interface class OrderSignals {
  Stream<void> watchOrders();
}

abstract interface class Repository {
  String? get userId;
  String get email;
  Stream<String?> get sessions;
  Future<void> signIn(String username, String password);
  Future<bool> register(
    String email,
    String password,
    String name,
    String phone,
    String username,
  );
  bool get googleEnabled;
  bool get linked;
  Future<void> linkGoogle();
  Future<void> google();
  Future<void> signOut();
  Future<void> password(String next);
  Future<Catalog> load(String? restaurant, String? branch, {String? day});
  Future<Data> command(String action, Data input);
  Future<String> upload(String restaurant, PreparedPhoto photo);
}
