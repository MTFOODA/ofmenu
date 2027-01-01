import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as img;
import 'package:ofmenu/application/controllers.dart';
import 'package:ofmenu/domain/catalog.dart';
import 'package:ofmenu/domain/menu_photo.dart';
import 'package:ofmenu/domain/repository.dart';
import 'package:ofmenu/presentation/dish_photo.dart';
import 'package:ofmenu/presentation/management.dart';
import 'package:ofmenu/presentation/shared.dart';

class _Repository implements Repository {
  int uploads = 0;
  final List<Data> saved = [];
  @override
  Future<Catalog> load(
    String? restaurant,
    String? branch, {
    String? day,
  }) async => const Catalog({});
  @override
  Future<String> upload(String restaurant, PreparedPhoto photo) async {
    expect(restaurant, 'r');
    uploads++;
    return 'https://example.com/food.webp';
  }

  @override
  Future<Data> command(String action, Data input) async {
    expect(action, 'item');
    saved.add({...input});
    return {};
  }

  @override
  dynamic noSuchMethod(Invocation i) => super.noSuchMethod(i);
}

void main() {
  testWidgets(
    'preview is local, cancel does not upload, save uploads one image with the selected effect',
    (tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final repo = _Repository();
      final bytes = img.encodeWebP(img.Image(width: 100, height: 80));
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: RepositoryProvider<Repository>.value(
              value: repo,
              child: BlocProvider(
                create: (_) => WorkspaceBloc(repo),
                child: Builder(
                  builder: (c) => TextButton(
                    onPressed: () => sheet<bool>(
                      c,
                      (_) => Editor(
                        'item',
                        const {'ar': 'برجر', 'en': 'Burger', 'price': 55},
                        const [
                          {'id': 'food', 'ar': 'وجبات', 'en': 'Food'},
                        ],
                        const [],
                        const {'rid': 'r'},
                        c,
                        'owner',
                        pickPhoto: () async => PreparedPhoto(bytes, 9000),
                      ),
                    ),
                    child: const Text('Edit'),
                  ),
                ),
              ),
            ),
          ),
        ),
      );
      Future<void> tap(String text) async {
        final target = find.text(text);
        await tester.ensureVisible(target);
        await tester.pump();
        await tester.tap(target);
        await tester.pump(const Duration(milliseconds: 350));
        await tester.pump();
      }

      for (final save in [false, true]) {
        await tap('Edit');
        await tester.pumpAndSettle();
        await tap('Choose photo');
        await tap('Slow zoom');
        expect(
          tester.widget<DishPhoto>(find.byType(DishPhoto)).photo.motion,
          PhotoMotion.drift,
        );
        await tap('Steam');
        await tester.ensureVisible(find.byType(DishPhoto));
        await tester.pump();
        await tester.pump(const Duration(milliseconds: 550));
        expect(
          tester.widget<DishPhoto>(find.byType(DishPhoto)).photo.motion,
          PhotoMotion.steam,
        );
        await tester.tap(find.byTooltip('Pause motion'));
        await tester.pumpAndSettle();
        expect(find.byTooltip('Play motion'), findsOneWidget);
        expect(repo.uploads, 0);
        expect(repo.saved, isEmpty);
        if (save) {
          await tap('Save');
        } else {
          Navigator.pop(tester.element(find.byType(Editor)));
        }
        await tester.pumpAndSettle();
        expect(find.byType(Editor), findsNothing);
        expect(tester.takeException(), isNull);
      }
      expect(repo.uploads, 1);
      expect(
        repo.saved.single['image'],
        'https://example.com/food.webp#ofmenu-steam',
      );
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );
}
