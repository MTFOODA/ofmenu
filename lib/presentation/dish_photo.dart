import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';

import '../domain/menu_photo.dart';
import 'shared.dart';

/// Same crop, duration and rendering for the editor and the customer menu.
class DishPhoto extends StatelessWidget {
  final MenuPhoto photo;
  final Uint8List? preview;
  const DishPhoto(this.photo, {super.key, this.preview});

  @override
  Widget build(BuildContext context) {
    final bytes = preview;
    final image = Image(
      image: bytes == null ? NetworkImage(photo.url) : MemoryImage(bytes),
      fit: BoxFit.cover,
      width: double.infinity,
      height: double.infinity,
      errorBuilder: (_, _, _) =>
          const Center(child: Icon(Icons.broken_image_outlined)),
    );
    return AspectRatio(
      aspectRatio: 16 / 9,
      child: ClipRRect(
        borderRadius: BorderRadius.circular(16),
        child: photo.motion == PhotoMotion.still
            ? image
            : _MovingPhoto(
                key: ValueKey((photo.url, photo.motion, bytes)),
                motion: photo.motion,
                child: image,
              ),
      ),
    );
  }
}

class _MovingPhoto extends StatefulWidget {
  final PhotoMotion motion;
  final Widget child;
  const _MovingPhoto({super.key, required this.motion, required this.child});
  @override
  State<_MovingPhoto> createState() => _MovingPhotoState();
}

class _MovingPhotoState extends State<_MovingPhoto>
    with SingleTickerProviderStateMixin {
  ScrollPosition? scroll;
  bool checking = false;
  late final controller = AnimationController(
    vsync: this,
    duration: const Duration(seconds: 8),
  );
  bool visible = false;
  bool? userPlay;
  bool reduceMotion = false;

  bool get playing => userPlay ?? !reduceMotion;
  void checkViewport() {
    if (checking) return;
    checking = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      checking = false;
      if (!mounted) return;
      final box = context.findRenderObject();
      if (box is! RenderBox || !box.attached || !box.hasSize) return;
      final viewport = RenderAbstractViewport.maybeOf(box);
      final bounds = MatrixUtils.transformRect(
        box.getTransformTo(viewport),
        box.paintBounds,
      );
      final onScreen =
          viewport == null || bounds.overlaps(viewport.paintBounds);
      if (visible != onScreen) {
        visible = onScreen;
        sync();
      }
    });
  }

  void sync() {
    if (visible && playing) {
      if (!controller.isAnimating) controller.repeat();
    } else {
      controller.stop();
    }
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final next = Scrollable.maybeOf(context)?.position;
    if (scroll != next) {
      scroll?.removeListener(checkViewport);
      scroll = next;
      scroll?.addListener(checkViewport);
    }
    final reduced = MediaQuery.disableAnimationsOf(context);
    if (reduceMotion != reduced) userPlay = null;
    reduceMotion = reduced;
    sync();
  }

  @override
  void dispose() {
    scroll?.removeListener(checkViewport);
    controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    checkViewport();
    return Stack(
      fit: StackFit.expand,
      children: [
        RepaintBoundary(
          child: AnimatedBuilder(
            animation: controller,
            child: widget.child,
            builder: (_, child) {
              final phase = controller.value * math.pi * 2;
              if (widget.motion == PhotoMotion.steam) {
                return CustomPaint(
                  foregroundPainter: _Steam(controller.value),
                  child: child,
                );
              }
              return Transform.scale(
                scale: 1.065 - .055 * math.cos(phase),
                alignment: Alignment(
                  .65 * math.sin(phase),
                  -.3 * math.cos(phase),
                ),
                child: child,
              );
            },
          ),
        ),
        PositionedDirectional(
          bottom: 6,
          end: 6,
          child: IconButton.filled(
            style: IconButton.styleFrom(
              backgroundColor: Colors.black54,
              foregroundColor: Colors.white,
            ),
            tooltip: playing
                ? t('إيقاف الحركة مؤقتًا', 'Pause motion')
                : t('تشغيل الحركة', 'Play motion'),
            icon: Icon(
              playing ? Icons.pause_rounded : Icons.play_arrow_rounded,
            ),
            onPressed: () {
              setState(() => userPlay = !playing);
              sync();
            },
          ),
        ),
      ],
    );
  }
}

/// Wisps emerge from the dish, drift sideways and fade as they rise.
class _Steam extends CustomPainter {
  final double time;
  const _Steam(this.time);
  @override
  void paint(Canvas canvas, Size size) {
    final h = size.height;
    final brush = Paint()
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;
    for (var i = 0; i < 5; i++) {
      final t = (time * 2 + i * .37) % 1;
      final x = size.width * (.29 + i * .105);
      final y = h * (.56 - .47 * t);
      final sway = h * .052 * math.sin(math.pi * (4 * t + i));
      final rise = h * (.095 + .23 * t);
      final path = Path()
        ..moveTo(x + sway * .45, y)
        ..cubicTo(
          x - sway,
          y - rise * .32,
          x + sway * 1.8,
          y - rise * .53,
          x + sway * .6,
          y - rise,
        );
      final opacity = math.sin(math.pi * t) * .36;
      brush
        ..shader = LinearGradient(
          begin: Alignment.bottomCenter,
          end: Alignment.topCenter,
          colors: [
            Colors.white.withValues(alpha: 0),
            Colors.white.withValues(alpha: opacity),
            Colors.white.withValues(alpha: 0),
          ],
        ).createShader(Rect.fromLTWH(0, y - rise, size.width, rise))
        ..strokeWidth = h * (.017 + .033 * t)
        ..maskFilter = MaskFilter.blur(BlurStyle.normal, h * (.012 + .019 * t));
      canvas.drawPath(path, brush);
    }
  }

  @override
  bool shouldRepaint(_Steam oldDelegate) => oldDelegate.time != time;
}

class MotionChoices extends StatelessWidget {
  final PhotoMotion selected;
  final ValueChanged<PhotoMotion> onChanged;
  const MotionChoices(this.selected, this.onChanged, {super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return stack([
      Text(
        t('معاينة الحركة قبل الحفظ', 'Preview motion before saving'),
        style: Theme.of(context).textTheme.titleMedium,
      ),
      Wrap(
        spacing: 8,
        runSpacing: 6,
        children: [
          for (final (mode, icon, label) in [
            (PhotoMotion.still, Icons.image_outlined, t('ثابتة', 'Still')),
            (
              PhotoMotion.drift,
              Icons.zoom_in_rounded,
              t('تقريب هادئ', 'Slow zoom'),
            ),
            (PhotoMotion.steam, Icons.air, t('بخار متصاعد', 'Steam')),
          ])
            ChoiceChip(
              label: Text(label),
              avatar: Icon(icon, size: 18),
              selected: mode == selected,
              onSelected: (_) => onChanged(mode),
            ),
        ],
      ),
    ], gap: 6);
  }
}
