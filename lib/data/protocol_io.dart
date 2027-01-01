import 'dart:io';

// Set the per-user callback only when the user starts Google OAuth on Windows.
Future<void> prepareCallback() async {
  if (!Platform.isWindows) return;
  const key = r'HKCU\Software\Classes\com.mtfooda.ofmenu';
  final reg = '${Platform.environment['SystemRoot']}\\System32\\reg.exe';
  final values = [
    [key, '/ve', '/d', 'URL:OFMenu'],
    [key, '/v', 'URL Protocol', '/d', ''],
    [
      key + r'\shell\open\command',
      '/ve',
      '/d',
      '"${Platform.resolvedExecutable}" "%1"',
    ],
  ];
  for (final args in values) {
    final result = await Process.run(reg, ['add', ...args, '/f']);
    if (result.exitCode != 0) throw StateError('Unable to register OFMenu');
  }
}
