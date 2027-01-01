import 'dart:typed_data';

enum PhotoMotion { still, drift, steam }

/// Motion belongs to the menu entry. A URL fragment keeps it out of Storage
/// requests and leaves previously saved plain image URLs valid.
class MenuPhoto {
  final String url;
  final PhotoMotion motion;

  const MenuPhoto(this.url, [this.motion = PhotoMotion.still]);

  factory MenuPhoto.parse(String value) {
    for (final mode in [PhotoMotion.drift, PhotoMotion.steam]) {
      final tag = '#ofmenu-${mode.name}';
      if (value.endsWith(tag)) {
        return MenuPhoto(value.substring(0, value.length - tag.length), mode);
      }
    }
    return MenuPhoto(value);
  }

  bool get available => url.startsWith('https://');
  String get value => !available || motion == PhotoMotion.still
      ? url
      : '$url#ofmenu-${motion.name}';
}

class PreparedPhoto {
  static const maxInput = 16 * 1024 * 1024;
  static const maxOutput = 256 * 1024;
  static const maxSide = 960;

  final Uint8List bytes;
  final int originalSize;
  PreparedPhoto(this.bytes, this.originalSize) {
    if (bytes.isEmpty || bytes.length > maxOutput) {
      throw const FormatException('Photo exceeds upload limit');
    }
  }
}
