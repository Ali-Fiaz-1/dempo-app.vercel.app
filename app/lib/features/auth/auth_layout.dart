import 'package:material_ui/material_ui.dart';

import '../../core/config.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';

/// Layout for the sign-in screens: a brand panel on wide screens, the form in a soft card.
/// On a phone or tablet only the form shows, on the same glowing background.
class AuthLayout extends StatelessWidget {
  const AuthLayout({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Scaffold(
      body: LayoutBuilder(
        builder: (context, constraints) {
          final wide = constraints.maxWidth >= 960;
          final phone = constraints.maxWidth < 520;
          final form = Center(
            child: SingleChildScrollView(
              padding: EdgeInsets.all(phone ? 16 : 28),
              child: Appear(
                delay: const Duration(milliseconds: 120),
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 440),
                  child: Container(
                    padding: EdgeInsets.all(phone ? 20 : 30),
                    decoration: BoxDecoration(
                      color: c.surface,
                      borderRadius: BorderRadius.circular(AppRadius.xl),
                      border: Border.all(color: c.border),
                      boxShadow: [BoxShadow(color: Colors.black.withValues(alpha: context.isDark ? 0.35 : 0.08), blurRadius: 40, offset: const Offset(0, 18))],
                    ),
                    child: child,
                  ),
                ),
              ),
            ),
          );
          if (!wide) return _Glow(child: SafeArea(child: form));
          return Row(
            children: [
              Expanded(flex: 5, child: Theme(data: buildDarkTheme(), child: const _BrandPanel())),
              Expanded(flex: 4, child: _Glow(child: form)),
            ],
          );
        },
      ),
    );
  }
}

/// Soft colour glows behind the form.
class _Glow extends StatelessWidget {
  const _Glow({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    final strength = context.isDark ? 0.20 : 0.12;
    return DecoratedBox(
      decoration: BoxDecoration(
        gradient: RadialGradient(center: const Alignment(0.9, -0.9), radius: 1.1, colors: [AppColors.primary.withValues(alpha: strength), Colors.transparent]),
      ),
      child: DecoratedBox(
        decoration: BoxDecoration(
          gradient: RadialGradient(center: const Alignment(-0.9, 1.0), radius: 0.9, colors: [AppColors.brandBlue.withValues(alpha: strength * 0.8), Colors.transparent]),
        ),
        child: child,
      ),
    );
  }
}

class _BrandPanel extends StatelessWidget {
  const _BrandPanel();

  static const _features = [
    (Icons.videocam_outlined, 'Office cameras help check sitting and work activity'),
    (Icons.speed_rounded, 'A daily score for every employee'),
    (Icons.apartment_rounded, 'All branches and staff in one place'),
    (Icons.notifications_active_outlined, 'Instant alerts when something needs attention'),
  ];

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Container(
      clipBehavior: Clip.hardEdge,
      decoration: const BoxDecoration(
        gradient: LinearGradient(colors: [Color(0xFF1B1647), Color(0xFF0B0C14)], begin: Alignment.topLeft, end: Alignment.bottomRight),
      ),
      child: Stack(
        children: [
          // Two large soft circles of brand colour, for depth.
          Positioned(top: -140, right: -120, child: _Blob(size: 420, color: AppColors.primary.withValues(alpha: 0.35))),
          Positioned(bottom: -160, left: -140, child: _Blob(size: 460, color: AppColors.brandBlue.withValues(alpha: 0.22))),
          Positioned.fill(
            child: LayoutBuilder(
              builder: (context, box) => SingleChildScrollView(
                padding: const EdgeInsets.all(56),
                child: ConstrainedBox(
                  constraints: BoxConstraints(minHeight: (box.maxHeight - 112).clamp(0, double.infinity)),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Appear(child: BrandMark(size: 46)),
                      Padding(
                        padding: const EdgeInsets.symmetric(vertical: 40),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Appear(
                              delay: const Duration(milliseconds: 100),
                              child: Text.rich(
                                TextSpan(
                                  children: [
                                    const TextSpan(text: 'Manage your team\n'),
                                    TextSpan(text: 'simply', style: TextStyle(foreground: Paint()..shader = AppColors.brand.createShader(const Rect.fromLTWH(0, 0, 220, 60)))),
                                    const TextSpan(text: ', in every branch.'),
                                  ],
                                ),
                                style: text.displaySmall?.copyWith(fontWeight: FontWeight.w800, height: 1.12, letterSpacing: -1),
                              ),
                            ),
                            const SizedBox(height: 16),
                            Appear(
                              delay: const Duration(milliseconds: 180),
                              child: Text(AppConfig.appFullName, style: text.titleMedium?.copyWith(color: context.colors.textSecondary)),
                            ),
                            const SizedBox(height: 32),
                            for (final (i, (icon, label)) in _features.indexed)
                              Appear(
                                delay: Duration(milliseconds: 260 + i * 90),
                                child: Container(
                                  margin: const EdgeInsets.only(bottom: 12),
                                  padding: const EdgeInsets.all(12),
                                  constraints: const BoxConstraints(maxWidth: 460),
                                  decoration: BoxDecoration(
                                    color: Colors.white.withValues(alpha: 0.05),
                                    borderRadius: BorderRadius.circular(AppRadius.lg),
                                    border: Border.all(color: Colors.white.withValues(alpha: 0.08)),
                                  ),
                                  child: Row(
                                    children: [
                                      Container(
                                        width: 40,
                                        height: 40,
                                        decoration: BoxDecoration(gradient: AppColors.brand, borderRadius: BorderRadius.circular(12)),
                                        child: Icon(icon, color: Colors.white, size: 20),
                                      ),
                                      const SizedBox(width: 14),
                                      Expanded(child: Text(label, style: text.bodyLarge)),
                                    ],
                                  ),
                                ),
                              ),
                          ],
                        ),
                      ),
                      Text('© 2026 DEMPO', style: text.bodySmall?.copyWith(color: context.colors.textMuted)),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Blob extends StatelessWidget {
  const _Blob({required this.size, required this.color});

  final double size;
  final Color color;

  @override
  Widget build(BuildContext context) => IgnorePointer(
        child: Container(
          width: size,
          height: size,
          decoration: BoxDecoration(shape: BoxShape.circle, gradient: RadialGradient(colors: [color, color.withValues(alpha: 0)])),
        ),
      );
}
