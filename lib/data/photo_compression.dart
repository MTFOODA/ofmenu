import 'dart:ui' as ui;

import 'package:flutter/foundation.dart';
import 'package:image/image.dart' as img;

import '../domain/menu_photo.dart';

typedef _Pixels = ({int width, int height, Uint8List rgba});

// Decode with the platform codec at display resolution. Re-encoding only
// the pixels drops EXIF, GPS, thumbnails and other source metadata.
Future<PreparedPhoto> preparePhoto(Uint8List input) async {
  if (input.isEmpty || input.length > PreparedPhoto.maxInput) {
    throw const FormatException('Invalid photo size');
  }
  final buffer = await ui.ImmutableBuffer.fromUint8List(input);
  try {
    final descriptor = await ui.ImageDescriptor.encoded(buffer);
    try {
      final w = descriptor.width, h = descriptor.height;
      if (w * h > 52000000 || w > 16384 || h > 16384) {
        throw const FormatException('Invalid dimensions');
      }
      final codec = await descriptor.instantiateCodec(
        targetWidth: w >= h && w > PreparedPhoto.maxSide
            ? PreparedPhoto.maxSide
            : null,
        targetHeight: h > w && h > PreparedPhoto.maxSide
            ? PreparedPhoto.maxSide
            : null,
      );
      try {
        if (codec.frameCount != 1) {
          throw const FormatException('Select a still photo');
        }
        final frame = await codec.getNextFrame();
        final photo = frame.image;
        try {
          final data = await photo.toByteData(
            format: ui.ImageByteFormat.rawStraightRgba,
          );
          if (data == null) throw const FormatException('Unreadable photo');
          final pixels = (
            width: photo.width,
            height: photo.height,
            rgba: Uint8List.sublistView(data),
          );
          final bytes = await compute(_encode, pixels);
          return PreparedPhoto(bytes, input.length);
        } finally {
          photo.dispose();
        }
      } finally {
        codec.dispose();
      }
    } finally {
      descriptor.dispose();
    }
  } finally {
    buffer.dispose();
  }
}

Uint8List _encode(_Pixels pixels) {
  var image = img.Image.fromBytes(
    width: pixels.width,
    height: pixels.height,
    bytes: pixels.rgba.buffer,
    bytesOffset: pixels.rgba.offsetInBytes,
    numChannels: 4,
  );
  for (final (edge, quality) in [
    (PreparedPhoto.maxSide, 78),
    (720, 68),
    (480, 60),
  ]) {
    if (image.width > edge || image.height > edge) {
      image = img.copyResize(
        image,
        width: image.width >= image.height ? edge : null,
        height: image.height > image.width ? edge : null,
        interpolation: img.Interpolation.linear,
      );
    }
    final encoded = img.encodeWebP(
      image,
      lossless: false,
      exact: false,
      singleFrame: true,
      quality: quality,
      method: 3,
    );
    if (encoded.length <= PreparedPhoto.maxOutput) return encoded;
  }
  throw const FormatException('Unable to fit photo into upload budget');
}
