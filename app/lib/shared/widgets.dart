import 'package:material_ui/material_ui.dart';

import '../core/config.dart';
import '../core/theme.dart';
import 'toast.dart';

export 'skeleton.dart';
export 'toast.dart';

/// Photos stored by the server come as `/api/v1/photos/<id>`; they live on the same server as the API.
String resolvePhotoUrl(String url) => url.startsWith('/') ? Uri.parse(AppConfig.apiBaseUrl).origin + url : url;

/// Round photo with the person's initials as a fallback.
class AppAvatar extends StatelessWidget {
  const AppAvatar({super.key, required this.name, this.url, this.size = 40});

  final String name;
  final String? url;
  final double size;

  String get _initials {
    final parts = name.trim().split(RegExp(r'\s+')).where((p) => p.isNotEmpty).toList();
    if (parts.isEmpty) return '?';
    return (parts.first[0] + (parts.length > 1 ? parts.last[0] : '')).toUpperCase();
  }

  @override
  Widget build(BuildContext context) {
    final fallback = Container(
      width: size,
      height: size,
      alignment: Alignment.center,
      decoration: const BoxDecoration(
        shape: BoxShape.circle,
        gradient: LinearGradient(colors: [AppColors.primary, AppColors.purple]),
      ),
      child: Text(
        _initials,
        style: TextStyle(color: Colors.white, fontWeight: FontWeight.w600, fontSize: size * 0.36),
      ),
    );
    if (url == null || url!.isEmpty) return fallback;
    return ClipOval(
      child: Image.network(
        resolvePhotoUrl(url!),
        width: size,
        height: size,
        fit: BoxFit.cover,
        errorBuilder: (_, _, _) => fallback,
        loadingBuilder: (context, child, progress) => progress == null ? child : fallback,
      ),
    );
  }
}

/// Coloured pill with a dot, e.g. Active, Late, On leave.
class AppBadge extends StatelessWidget {
  const AppBadge(this.label, {super.key, required this.color, this.dot = true});

  final String label;
  final Color color;
  final bool dot;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(color: color.withValues(alpha: 0.14), borderRadius: BorderRadius.circular(20)),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (dot) ...[
            Container(width: 6, height: 6, decoration: BoxDecoration(color: color, shape: BoxShape.circle)),
            const SizedBox(width: 6),
          ],
          Text(label, style: TextStyle(color: color, fontSize: 12, fontWeight: FontWeight.w600)),
        ],
      ),
    );
  }
}

/// Status pill for records such as Active, Inactive, On leave.
class StatusChip extends StatelessWidget {
  const StatusChip(this.status, {super.key});

  final String status;

  static const _grey = Color(0xFF8A97AB);

  static (String, Color) describe(String status) => switch (status) {
        'active' => ('Active', AppColors.accent),
        'inactive' => ('Inactive', _grey),
        'on_leave' => ('On leave', AppColors.warning),
        _ => (status, AppColors.info),
      };

  @override
  Widget build(BuildContext context) {
    final (label, color) = describe(status);
    return AppBadge(label, color: color);
  }
}

/// Title row at the top of each page: title, optional subtitle, actions on the right.
class PageHeader extends StatelessWidget {
  const PageHeader({super.key, required this.title, this.subtitle, this.actions = const []});

  final String title;
  final String? subtitle;
  final List<Widget> actions;

  @override
  Widget build(BuildContext context) {
    final heading = IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(width: 5, margin: const EdgeInsets.symmetric(vertical: 3), decoration: BoxDecoration(gradient: AppColors.brand, borderRadius: BorderRadius.circular(4))),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: context.text.headlineSmall?.copyWith(fontWeight: FontWeight.w800, letterSpacing: -0.6)),
                if (subtitle != null) ...[
                  const SizedBox(height: 4),
                  Text(subtitle!, style: context.text.bodyMedium?.copyWith(color: context.colors.textSecondary)),
                ],
              ],
            ),
          ),
        ],
      ),
    );
    return Appear(
      child: LayoutBuilder(
      builder: (context, constraints) {
        if (constraints.maxWidth < 640 || actions.isEmpty) {
          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              heading,
              if (actions.isNotEmpty) ...[
                const SizedBox(height: AppSpace.md),
                Wrap(spacing: AppSpace.sm, runSpacing: AppSpace.sm, children: actions),
              ],
            ],
          );
        }
        return Row(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Expanded(child: heading),
            Wrap(spacing: AppSpace.sm, runSpacing: AppSpace.sm, children: actions),
          ],
        );
      },
      ),
    );
  }
}

/// KPI card: icon, value and label, with an optional trend.
class StatCard extends StatelessWidget {
  const StatCard({
    super.key,
    required this.label,
    required this.value,
    required this.icon,
    this.color = AppColors.primary,
    this.caption,
    this.onTap,
  });

  final String label;
  final String value;
  final IconData icon;
  final Color color;
  final String? caption;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Appear(
      child: HoverCard(
      onTap: onTap,
      child: DecoratedBox(
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(AppRadius.lg),
          gradient: RadialGradient(center: const Alignment(1.1, -1.4), radius: 1.3, colors: [color.withValues(alpha: context.isDark ? 0.16 : 0.09), color.withValues(alpha: 0)]),
        ),
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Row(
          children: [
            Container(
              width: 46,
              height: 46,
              decoration: BoxDecoration(
                gradient: LinearGradient(colors: [color.withValues(alpha: 0.28), color.withValues(alpha: 0.10)], begin: Alignment.topLeft, end: Alignment.bottomRight),
                borderRadius: BorderRadius.circular(14),
              ),
              child: Icon(icon, color: color, size: 22),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(label, style: context.text.bodySmall?.copyWith(color: c.textSecondary)),
                  const SizedBox(height: 4),
                  _CountUp(value: value, style: context.text.headlineSmall?.copyWith(fontWeight: FontWeight.w800, letterSpacing: -0.5, fontFeatures: tabularFigures)),
                  if (caption != null) Text(caption!, style: context.text.bodySmall?.copyWith(color: c.textMuted)),
                ],
              ),
            ),
            if (onTap != null) Icon(Icons.arrow_outward_rounded, size: 16, color: c.textMuted),
          ],
        ),
      ),
      ),
      ),
    );
  }
}

/// Cards in equal columns and equal heights. The number of columns follows the width, and a single card is never
/// left alone on the last row. Use it for every row of stat cards so pages line up the same way.
/// Figma number card: small title, big number, one line under it.
class FigureCard extends StatelessWidget {
  const FigureCard({super.key, required this.label, required this.value, this.caption, this.valueColor, this.captionColor, this.onTap});

  final String label;
  final String value;
  final String? caption;
  final Color? valueColor;
  final Color? captionColor;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Appear(
      child: HoverCard(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(20, 16, 20, 16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(label, style: TextStyle(color: c.textSecondary, fontSize: 14)),
              const SizedBox(height: 4),
              FittedBox(fit: BoxFit.scaleDown, child: Text(value, style: TextStyle(fontSize: 32, height: 1.15, fontWeight: FontWeight.w800, color: valueColor ?? c.textPrimary, fontFeatures: tabularFigures))),
              if (caption != null) Text(caption!, maxLines: 2, overflow: TextOverflow.ellipsis, style: TextStyle(color: captionColor ?? AppColors.primary, fontSize: 12.5)),
            ],
          ),
        ),
      ),
    );
  }
}

class CardGrid extends StatelessWidget {
  const CardGrid({super.key, required this.children, this.minTileWidth = 210, this.maxColumns = 4, this.gap = 16});

  final List<Widget> children;
  final double minTileWidth;
  final int maxColumns;
  final double gap;

  /// How many columns fit [width] for [count] cards.
  static int columnsFor(double width, int count, {double minTileWidth = 210, int maxColumns = 4, double gap = 16}) {
    if (count <= 1) return 1;
    var cols = ((width + gap) / (minTileWidth + gap)).floor().clamp(1, maxColumns).clamp(1, count);
    if (count % cols != 0) {
      // Prefer full rows: 8 cards sit 4+4 (not 6+2 or 3+3+2).
      for (var k = cols - 1; k >= 2 && k >= cols - 2; k--) {
        if (count % k == 0) {
          cols = k;
          break;
        }
      }
    }
    if (cols > 2 && count > cols && count % cols == 1) cols--; // never one card alone on the last row
    return cols;
  }

  @override
  Widget build(BuildContext context) {
    if (children.isEmpty) return const SizedBox.shrink();
    return LayoutBuilder(
      builder: (context, box) {
        final cols = columnsFor(box.maxWidth, children.length, minTileWidth: minTileWidth, maxColumns: maxColumns, gap: gap);
        final rows = <Widget>[];
        for (var i = 0; i < children.length; i += cols) {
          final cells = <Widget>[];
          for (var j = 0; j < cols; j++) {
            if (j > 0) cells.add(SizedBox(width: gap));
            cells.add(Expanded(child: i + j < children.length ? children[i + j] : const SizedBox.shrink()));
          }
          if (rows.isNotEmpty) rows.add(SizedBox(height: gap));
          rows.add(IntrinsicHeight(child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: cells)));
        }
        return Column(children: rows);
      },
    );
  }
}

/// A whole number counts up to its value when the card arrives; any other text is shown as it is.
class _CountUp extends StatelessWidget {
  const _CountUp({required this.value, this.style});

  final String value;
  final TextStyle? style;

  @override
  Widget build(BuildContext context) {
    final n = RegExp(r'^\d{1,6}$').hasMatch(value) ? int.parse(value) : null;
    if (n == null || n == 0) return Text(value, style: style);
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: n.toDouble()),
      duration: const Duration(milliseconds: 700),
      curve: Curves.easeOutCubic,
      builder: (_, v, _) => Text(v.round().toString(), style: style),
    );
  }
}

/// Card that lifts its border a little on hover; tappable when [onTap] is set.
class HoverCard extends StatefulWidget {
  const HoverCard({super.key, required this.child, this.onTap, this.padding});

  final Widget child;
  final VoidCallback? onTap;
  final EdgeInsetsGeometry? padding;

  @override
  State<HoverCard> createState() => _HoverCardState();
}

class _HoverCardState extends State<HoverCard> {
  bool _hover = false;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final active = _hover && widget.onTap != null;
    final lift = _hover ? -2.0 : 0.0;
    return MouseRegion(
      onEnter: (_) => setState(() => _hover = true),
      onExit: (_) => setState(() => _hover = false),
      cursor: widget.onTap != null ? SystemMouseCursors.click : MouseCursor.defer,
      child: AnimatedContainer(
        duration: AppMotion.fast,
        curve: AppMotion.curve,
        padding: widget.padding,
        transform: Matrix4.translationValues(0, lift, 0),
        decoration: BoxDecoration(
          color: c.surface,
          borderRadius: BorderRadius.circular(AppRadius.lg),
          border: Border.all(color: active ? AppColors.primary.withValues(alpha: 0.5) : c.border),
          boxShadow: _hover
              ? [BoxShadow(color: (active ? AppColors.primary : Colors.black).withValues(alpha: context.isDark ? 0.28 : 0.08), blurRadius: 22, offset: const Offset(0, 8))]
              : (context.isDark ? null : [BoxShadow(color: Colors.black.withValues(alpha: 0.03), blurRadius: 10, offset: const Offset(0, 2))]),
        ),
        child: Material(
          type: MaterialType.transparency,
          child: InkWell(
            borderRadius: BorderRadius.circular(AppRadius.lg),
            onTap: widget.onTap,
            child: widget.child,
          ),
        ),
      ),
    );
  }
}

/// Card with a title, used for dashboard sections.
class SectionCard extends StatelessWidget {
  const SectionCard({super.key, required this.title, required this.child, this.trailing, this.subtitle});

  final String title;
  final String? subtitle;
  final Widget child;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) {
    return Appear(
      child: Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(width: 8, height: 8, margin: const EdgeInsets.only(right: 10), decoration: const BoxDecoration(gradient: AppColors.brand, shape: BoxShape.circle)),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(title, style: context.text.titleMedium?.copyWith(fontWeight: FontWeight.w700, letterSpacing: -0.2)),
                      if (subtitle != null)
                        Text(subtitle!, style: context.text.bodySmall?.copyWith(color: context.colors.textSecondary)),
                    ],
                  ),
                ),
                ?trailing,
              ],
            ),
            const SizedBox(height: 14),
            child,
          ],
        ),
      ),
      ),
    );
  }
}

/// Friendly empty or error state: icon, title, a line of help and an optional action.
class EmptyState extends StatelessWidget {
  const EmptyState({
    super.key,
    required this.title,
    this.message,
    this.icon = Icons.inbox_outlined,
    this.color,
    this.action,
    this.compact = false,
  });

  final String title;
  final String? message;
  final IconData icon;
  final Color? color;
  final Widget? action;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final tint = color ?? AppColors.primary;
    return Center(
      child: Padding(
        padding: EdgeInsets.all(compact ? AppSpace.lg : AppSpace.xxl),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 380),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(shape: BoxShape.circle, border: Border.all(color: tint.withValues(alpha: 0.18))),
                child: Container(
                  width: compact ? 48 : 64,
                  height: compact ? 48 : 64,
                  decoration: BoxDecoration(
                    gradient: LinearGradient(colors: [tint.withValues(alpha: 0.26), tint.withValues(alpha: 0.08)], begin: Alignment.topLeft, end: Alignment.bottomRight),
                    shape: BoxShape.circle,
                  ),
                  child: Icon(icon, size: compact ? 24 : 30, color: tint),
                ),
              ),
              const SizedBox(height: AppSpace.lg),
              Text(title, textAlign: TextAlign.center, style: context.text.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
              if (message != null) ...[
                const SizedBox(height: 6),
                Text(message!, textAlign: TextAlign.center, style: TextStyle(color: c.textSecondary, height: 1.4)),
              ],
              if (action != null) ...[const SizedBox(height: AppSpace.lg), action!],
            ],
          ),
        ),
      ),
    );
  }
}

class ErrorView extends StatelessWidget {
  const ErrorView({super.key, required this.message, this.onRetry});

  final String message;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    return EmptyState(
      title: 'Something went wrong',
      message: message,
      icon: Icons.cloud_off_rounded,
      color: AppColors.danger,
      action: onRetry == null
          ? null
          : OutlinedButton.icon(onPressed: onRetry, icon: const Icon(Icons.refresh, size: 18), label: const Text('Try again')),
    );
  }
}

class EmptyView extends StatelessWidget {
  const EmptyView({super.key, required this.message, this.icon = Icons.inbox_outlined, this.action});

  final String message;
  final IconData icon;
  final Widget? action;

  @override
  Widget build(BuildContext context) => EmptyState(title: message, icon: icon, action: action, compact: true);
}

/// A label/value row used in detail dialogs.
class InfoRow extends StatelessWidget {
  const InfoRow({super.key, required this.label, required this.value, this.icon});

  final String label;
  final String? value;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (icon != null) ...[Icon(icon, size: 18, color: c.textSecondary), const SizedBox(width: 10)],
          SizedBox(width: 120, child: Text(label, style: TextStyle(color: c.textSecondary))),
          Expanded(child: Text(value == null || value!.isEmpty ? '—' : value!)),
        ],
      ),
    );
  }
}

/// Small keyboard key, e.g. Ctrl K.
class KeyHint extends StatelessWidget {
  const KeyHint(this.label, {super.key});

  final String label;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
      decoration: BoxDecoration(
        color: c.surfaceHigh,
        borderRadius: BorderRadius.circular(5),
        border: Border.all(color: c.border),
      ),
      child: Text(label, style: TextStyle(fontSize: 11, color: c.textSecondary, fontWeight: FontWeight.w600)),
    );
  }
}

/// DEMPO logo mark.
class BrandMark extends StatelessWidget {
  const BrandMark({super.key, this.size = 40, this.showName = true});

  final double size;
  final bool showName;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: size,
          height: size,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(size * 0.28),
            gradient: AppColors.brand,
            boxShadow: [BoxShadow(color: AppColors.primary.withValues(alpha: 0.35), blurRadius: size * 0.4, offset: Offset(0, size * 0.12))],
          ),
          child: CustomPaint(painter: _LogoPainter()),
        ),
        if (showName) ...[
          const SizedBox(width: 10),
          Text('DEMPO', style: TextStyle(fontSize: size * 0.48, fontWeight: FontWeight.w800, letterSpacing: 1.4)),
        ],
      ],
    );
  }
}

/// The logo mark: three rising bars and a dot above the tallest (growth, and a person reaching the goal).
/// The same drawing is used for the app icons and the loading screen.
class _LogoPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final u = size.width;
    final paint = Paint()..color = Colors.white;
    // The mark (bars + dot) is centred: the same space above the dot as below the bars.
    final w = u * 0.15, gap = u * 0.09, base = u * 0.806;
    final left = (u - (3 * w + 2 * gap)) / 2;
    const heights = [0.17, 0.28, 0.39];
    for (var i = 0; i < 3; i++) {
      final x = left + i * (w + gap);
      canvas.drawRRect(RRect.fromLTRBR(x, base - u * heights[i], x + w, base, Radius.circular(w / 2)), paint);
    }
    final r = w * 0.55;
    canvas.drawCircle(Offset(left + 2 * (w + gap) + w / 2, base - u * 0.39 - r * 1.7), r, paint);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Lets a card or section arrive softly: it fades in and rises a little, once. [delay] staggers a row of them.
class Appear extends StatefulWidget {
  const Appear({super.key, required this.child, this.delay = Duration.zero});

  final Widget child;
  final Duration delay;

  @override
  State<Appear> createState() => _AppearState();
}

class _AppearState extends State<Appear> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: widget.delay + AppMotion.enter)..forward();
  late final Animation<double> _t = CurvedAnimation(
    parent: _c,
    curve: Interval(widget.delay.inMilliseconds / (widget.delay + AppMotion.enter).inMilliseconds, 1, curve: Curves.easeOutCubic),
  );

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => FadeTransition(
        opacity: _t,
        child: SlideTransition(position: Tween(begin: const Offset(0, 0.06), end: Offset.zero).animate(_t), child: widget.child),
      );
}

void showMessage(BuildContext context, String message, {bool error = false}) {
  AppToast.show(context, message, kind: error ? ToastKind.error : ToastKind.success);
}

/// A stored 24-hour time ("18:05") as people read it in the office: 6:05 PM. Null shows as "…".
String t12(String? hhmm) {
  if (hhmm == null) return '…';
  final m = RegExp(r'^(\d{1,2}):(\d{2})').firstMatch(hhmm);
  if (m == null) return hhmm;
  final h = int.parse(m.group(1)!);
  return '${h % 12 == 0 ? 12 : h % 12}:${m.group(2)} ${h < 12 ? 'AM' : 'PM'}';
}

/// Buttons that sit in a row with search boxes and dropdowns (date pickers, Refresh): same height as those fields.
final ButtonStyle kFilterButton = OutlinedButton.styleFrom(minimumSize: const Size(0, 54));
