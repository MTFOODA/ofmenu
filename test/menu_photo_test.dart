import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as img;
import 'package:ofmenu/data/photo_compression.dart';
import 'package:ofmenu/domain/menu_photo.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('keeps old URLs and motion changes separate from the image bytes', () {
    const url = 'https://example.com/burger.webp?cache=1';
    for (final effect in PhotoMotion.values) {
      final saved = MenuPhoto(url, effect);
      final loaded = MenuPhoto.parse(saved.value);
      expect(loaded.url, url);
      expect(loaded.motion, effect);
    }
    expect(MenuPhoto.parse(url).value, url);
    expect(const MenuPhoto('', PhotoMotion.steam).value, '');
  });

  test(
    'resizes a landscape JPEG and produces a decodable bounded WebP',
    () async {
      final raw = img.Image(width: 1800, height: 1200);
      img.fill(raw, color: img.ColorRgb8(206, 112, 61));
      final source = img.encodeJpg(raw);
      final photo = await preparePhoto(source);
      expect(photo.originalSize, source.length);
      expect(photo.bytes.length, lessThanOrEqualTo(PreparedPhoto.maxOutput));
      expect(String.fromCharCodes(photo.bytes.sublist(8, 12)), 'WEBP');
      final codec = await ui.instantiateImageCodec(photo.bytes);
      final frame = await codec.getNextFrame();
      expect(frame.image.width, 960);
      expect(frame.image.height, 640);
      frame.image.dispose();
      codec.dispose();
    },
  );

  test('preserves transparency on a small PNG without enlarging it', () async {
    final source = img.Image(width: 48, height: 60, numChannels: 4);
    source.setPixelRgba(2, 3, 40, 40, 10, 255);
    final prepared = await preparePhoto(img.encodePng(source));
    final decoded = img.decodeWebP(prepared.bytes)!;
    expect((decoded.width, decoded.height), (48, 60));
    expect(decoded.getPixel(0, 0).a, 0);
    expect(decoded.getPixel(2, 3).a, 255);
  });

  test('rejects unreadable and oversized files', () async {
    await expectLater(preparePhoto(Uint8List(0)), throwsFormatException);
    await expectLater(preparePhoto(Uint8List(12)), throwsA(anything));
    await expectLater(
      preparePhoto(Uint8List(PreparedPhoto.maxInput + 1)),
      throwsFormatException,
    );
    expect(
      () => PreparedPhoto(Uint8List(PreparedPhoto.maxOutput + 1), 0),
      throwsFormatException,
    );
  });
}
