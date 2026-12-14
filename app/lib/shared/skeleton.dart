import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';

/// Gives every [SkeletonBox] below it one soft moving shine.
class Skeleton extends StatefulWidget {
  const Skeleton({super.key, required this.child});

  final Widget child;

  @override
  State<Skeleton> createState() => _SkeletonState();
}

class _SkeletonState extends State<Skeleton> with SingleTickerProviderStateMixin {
  late final _controller = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400))..repeat();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Semantics(
      label: 'Loading',
      child: AnimatedBuilder(
        animation: _controller,
        child: widget.child,
        builder: (context, child) {
          final t = _controller.value * 3 - 1; // -1 .. 2
          return ShaderMask(
            blendMode: BlendMode.srcATop,
            shaderCallback: (bounds) => LinearGradient(
              begin: Alignment.centerLeft,
              end: Alignment.centerRight,
              colors: [c.skeleton, c.skeletonHighlight, c.skeleton],
              stops: [(t - 0.3).clamp(0.0, 1.0), t.clamp(0.0, 1.0), (t + 0.3).clamp(0.0, 1.0)],
            ).createShader(bounds),
            child: child,
          );
        },
      ),
    );
  }
}

/// A grey placeholder block. Put it inside a [Skeleton].
class SkeletonBox extends StatelessWidget {
  const SkeletonBox({super.key, this.width, this.height = 14, this.radius = AppRadius.sm, this.circle = false});

  final double? width;
  final double height;
  final double radius;
  final bool circle;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: circle ? height : width,
      height: height,
      decoration: BoxDecoration(
        color: context.colors.skeleton,
        shape: circle ? BoxShape.circle : BoxShape.rectangle,
        borderRadius: circle ? null : BorderRadius.circular(radius),
      ),
    );
  }
}

/// Placeholder for a list or table while it loads.
class SkeletonList extends StatelessWidget {
  const SkeletonList({super.key, this.rows = 6, this.avatar = true});

  final int rows;
  final bool avatar;

  @override
  Widget build(BuildContext context) {
    return Skeleton(
      child: Column(
        children: [
          for (var i = 0; i < rows; i++)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 10),
              child: Row(
                children: [
                  if (avatar) ...[const SkeletonBox(height: 36, circle: true), const SizedBox(width: 12)],
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        FractionallySizedBox(widthFactor: i.isEven ? 0.45 : 0.35, child: const SkeletonBox(height: 12)),
                        const SizedBox(height: 8),
                        FractionallySizedBox(widthFactor: i.isEven ? 0.25 : 0.3, child: const SkeletonBox(height: 10)),
                      ],
                    ),
                  ),
                  const SkeletonBox(width: 64, height: 22, radius: 11),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

/// Placeholder for a row of KPI cards.
class SkeletonCards extends StatelessWidget {
  const SkeletonCards({super.key, this.count = 4, this.height = 92});

  final int count;
  final double height;

  @override
  Widget build(BuildContext context) {
    return Skeleton(
      child: LayoutBuilder(
        builder: (context, constraints) {
          final perRow = constraints.maxWidth >= 1000 ? count : (constraints.maxWidth >= 560 ? 2 : 1);
          final width = (constraints.maxWidth - (perRow - 1) * AppSpace.lg) / perRow;
          return Wrap(
            spacing: AppSpace.lg,
            runSpacing: AppSpace.lg,
            children: [for (var i = 0; i < count; i++) SkeletonBox(width: width, height: height, radius: AppRadius.lg)],
          );
        },
      ),
    );
  }
}
