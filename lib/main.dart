import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'data/supabase_repository.dart';
import 'domain/repository.dart';
import 'application/controllers.dart';
import 'presentation/auth.dart';
import 'presentation/workspace.dart';
import 'presentation/shared.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  const url = String.fromEnvironment(
    'SUPABASE_URL',
    defaultValue: 'https://rdnamocolwecyaomkcvt.supabase.co',
  );
  const key = String.fromEnvironment(
    'SUPABASE_PUBLISHABLE_KEY',
    defaultValue: 'sb_publishable_tfKTVPJIJJxJMdjsg5dRoQ_R9KzkRGb',
  );
  Repository? repo;
  if (url.startsWith('https://') &&
      key.isNotEmpty &&
      !key.startsWith('sb_secret_')) {
    await Supabase.initialize(url: url, publishableKey: key);
    repo = SupabaseRepository(Supabase.instance.client);
  }
  final prefs = await SharedPreferences.getInstance();
  runApp(
    BlocProvider(create: (_) => SettingsCubit(prefs), child: OFMenu(repo)),
  );
}

class OFMenu extends StatelessWidget {
  final Repository? repository;
  const OFMenu(this.repository, {super.key});
  @override
  Widget build(BuildContext context) {
    final s = context.watch<SettingsCubit>().state;
    final repo = repository;
    return MaterialApp(
      title: 'OFMenu',
      debugShowCheckedModeBanner: false,
      locale: Locale(s.ar ? 'ar' : 'en'),
      supportedLocales: const [Locale('ar'), Locale('en')],
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      theme: menuTheme(s.dark),
      home: repo == null
          ? const Scaffold(
              body: Center(
                child: Text('OFMenu • Supabase configuration required'),
              ),
            )
          : RepositoryProvider.value(
              value: repo,
              child: BlocProvider(
                create: (_) => SessionCubit(repo),
                child: BlocBuilder<SessionCubit, String?>(
                  builder: (context, user) {
                    if (user == null) return const AuthPage();
                    return MultiBlocProvider(
                      key: ValueKey(user),
                      providers: [
                        BlocProvider(create: (_) => WorkspaceBloc(repo)),
                        BlocProvider(create: (_) => BasketCubit()),
                      ],
                      child: const Workspace(),
                    );
                  },
                ),
              ),
            ),
    );
  }
}
