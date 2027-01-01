import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:image/image.dart' as img;
import 'package:ofmenu/data/supabase_repository.dart';
import 'package:ofmenu/domain/menu_photo.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

void main() {
  test(
    'Storage gets WebP once per path and permission failures are surfaced',
    () async {
      final objects = <String>{};
      final transport = MockClient((request) async {
        expect(request.method, 'POST');
        expect(request.headers['x-upsert'], isNot('true'));
        expect(latin1.decode(request.bodyBytes), contains('image/webp'));
        final path = request.url.path;
        if (path.contains('/denied/')) {
          return http.Response(
            '{"error":"Forbidden","message":"permission denied"}',
            403,
          );
        }
        if (!objects.add(path)) {
          return http.Response(
            '{"error":"Duplicate","message":"The resource already exists"}',
            400,
          );
        }
        return http.Response(jsonEncode({'Key': path}), 200);
      });
      final client = SupabaseClient(
        'https://example.invalid',
        'test',
        httpClient: transport,
      );
      addTearDown(client.dispose);
      final repo = SupabaseRepository(client);
      final photo = PreparedPhoto(
        img.encodeWebP(img.Image(width: 40, height: 40)),
        1024,
      );
      final first = await repo.upload('first', photo);
      expect(first, endsWith('.webp'));
      expect(await repo.upload('first', photo), first);
      expect(await repo.upload('second', photo), isNot(first));
      expect(objects.length, 2);
      await expectLater(
        repo.upload('denied', photo),
        throwsA(isA<StorageException>()),
      );
    },
  );
}
