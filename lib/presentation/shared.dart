import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../domain/catalog.dart';
import '../domain/repository.dart';
import '../application/controllers.dart';

const espresso = Color(0xff392317), amber = Color(0xffffc547);
ThemeData menuTheme(bool dark) {
  final colors =
      ColorScheme.fromSeed(
        seedColor: const Color(0xffc04b0b),
        brightness: dark ? Brightness.dark : Brightness.light,
      ).copyWith(
        surface: dark ? const Color(0xff211d1c) : Colors.white,
        primary: dark ? const Color(0xffffad75) : const Color(0xffae4007),
      );
  final border = OutlineInputBorder(
    borderRadius: BorderRadius.circular(15),
    borderSide: BorderSide(color: colors.outlineVariant),
  );
  return ThemeData(
    useMaterial3: true,
    colorScheme: colors,
    scaffoldBackgroundColor: dark
        ? const Color(0xff161414)
        : const Color(0xfffffaf0),
    appBarTheme: AppBarTheme(
      backgroundColor: colors.surface,
      scrolledUnderElevation: 1,
    ),
    cardTheme: CardThemeData(
      elevation: 0,
      color: colors.surface,
      margin: EdgeInsets.zero,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        side: BorderSide(color: colors.outlineVariant.withValues(alpha: .6)),
        borderRadius: BorderRadius.circular(22),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size(48, 49),
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(15)),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: colors.surface,
      border: border,
      enabledBorder: border,
      contentPadding: const EdgeInsets.symmetric(horizontal: 15, vertical: 16),
    ),
  );
}

extension UI on BuildContext {
  bool get ar => Localizations.localeOf(this).languageCode == 'ar';
  String t(String arabic, String english) => ar ? arabic : english;
  String cash(num amount) => '${amount.toStringAsFixed(2)} ${t("ج.م", "EGP")}';
  String label(Data? d) => d?.name(ar) ?? '';
  WorkspaceBloc get bloc => read<WorkspaceBloc>();
  Repository get repo => read<Repository>();
  BasketCubit get cart => read<BasketCubit>();
  void toast(String msg) => ScaffoldMessenger.of(this)
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(content: Text(msg), behavior: SnackBarBehavior.floating),
    );
}

class Brand extends StatelessWidget {
  final bool large;
  const Brand({super.key, this.large = false});
  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    textDirection: TextDirection.ltr,
    children: [
      ClipRRect(
        borderRadius: BorderRadius.circular(large ? 18 : 11),
        child: Image.asset(
          'assets/ofmenu.png',
          width: large ? 68 : 38,
          height: large ? 68 : 38,
          filterQuality: FilterQuality.high,
        ),
      ),
      const SizedBox(width: 10),
      Text(
        'OFMenu',
        style: TextStyle(
          fontFamily: 'Georgia',
          fontSize: large ? 36 : 23,
          fontWeight: FontWeight.w900,
          letterSpacing: -1.1,
        ),
      ),
    ],
  );
}

class SettingsButtons extends StatelessWidget {
  final bool logged;
  const SettingsButtons({super.key, this.logged = false});
  @override
  Widget build(BuildContext context) {
    final cubit = context.watch<SettingsCubit>();
    void save({bool? ar, bool? dark}) {
      cubit.change(ar: ar, dark: dark);
      if (logged) {
        context.bloc.run('preferences', {
          'lang': cubit.state.ar ? 'ar' : 'en',
          'dark': cubit.state.dark,
        });
      }
    }

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        TextButton(
          onPressed: () => save(ar: !context.ar),
          child: Text(context.t('EN', 'عربي')),
        ),
        IconButton(
          tooltip: context.t('المظهر', 'Theme'),
          onPressed: () => save(dark: !cubit.state.dark),
          icon: Icon(
            cubit.state.dark
                ? Icons.light_mode_outlined
                : Icons.dark_mode_outlined,
          ),
        ),
      ],
    );
  }
}

Widget title(String text) => Text(
  text,
  style: const TextStyle(
    fontSize: 23,
    fontWeight: FontWeight.w800,
    height: 1.4,
  ),
);
Widget stack(List<Widget> children, {double gap = 14}) => Column(
  mainAxisSize: MainAxisSize.min,
  crossAxisAlignment: CrossAxisAlignment.stretch,
  spacing: gap,
  children: children,
);
Widget panel(List<Widget> children) => Card(
  child: Padding(padding: const EdgeInsets.all(18), child: stack(children)),
);
Widget empty(BuildContext c, [String? message]) => Padding(
  padding: const EdgeInsets.symmetric(vertical: 45),
  child: Center(
    child: stack([
      const Icon(Icons.inbox_outlined, size: 46),
      Text(
        message ?? c.t('لا توجد بيانات لعرضها', 'Nothing to show yet'),
        textAlign: TextAlign.center,
      ),
    ]),
  ),
);
Widget tiles(List<Widget> children, {double width = 300}) => LayoutBuilder(
  builder: (context, b) {
    final n = (b.maxWidth / width).floor().clamp(1, 5);
    return Wrap(
      spacing: 14,
      runSpacing: 14,
      children: [
        for (final w in children)
          SizedBox(width: (b.maxWidth - 14 * (n - 1)) / n, child: w),
      ],
    );
  },
);
Future<bool> confirm(BuildContext c, String message) async =>
    await showDialog<bool>(
      context: c,
      builder: (d) => AlertDialog(
        title: Text(message),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(d, false),
            child: Text(c.t('رجوع', 'Back')),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(d, true),
            child: Text(c.t('تأكيد', 'Confirm')),
          ),
        ],
      ),
    ) ??
    false;
Future<T?> sheet<T>(BuildContext c, WidgetBuilder builder) =>
    showModalBottomSheet<T>(
      context: c,
      useSafeArea: true,
      isScrollControlled: true,
      showDragHandle: true,
      constraints: const BoxConstraints(maxWidth: 620),
      builder: (d) => SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(
          22,
          0,
          22,
          MediaQuery.viewInsetsOf(d).bottom + 28,
        ),
        child: SafeArea(top: false, child: builder(d)),
      ),
    );
String seatName(BuildContext c, String label) => label
    .replaceFirst('table', c.t('طاولة', 'Table'))
    .replaceFirst('chair', c.t('كرسي', 'Chair'));
String dateText(dynamic input) =>
    DateTime.tryParse('$input')?.toLocal().toString().substring(0, 16) ?? '';
String roleLabel(BuildContext c, String role) => switch (role) {
  'admin' => c.t('إدارة المنصة', 'Platform'),
  'owner' => c.t('مدير المطعم', 'Restaurant manager'),
  'branch' => c.t('مسؤول الفرع', 'Branch lead'),
  'employee' => c.t('موظف الفرع', 'Employee'),
  _ => c.t('العميل', 'Customer'),
};
