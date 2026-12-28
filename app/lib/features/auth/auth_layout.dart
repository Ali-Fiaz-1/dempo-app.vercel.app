import 'package:material_ui/material_ui.dart';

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
              Expanded(flex: 4, child: _Glow(child: form)),
              Expanded(flex: 5, child: Theme(data: buildDarkTheme(), child: const _BrandPanel())),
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

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Container(
      clipBehavior: Clip.hardEdge,
      decoration: const BoxDecoration(
        gradient: LinearGradient(colors: [Color(0xFF12275A), Color(0xFF0A0F1C)], begin: Alignment.topLeft, end: Alignment.bottomRight),
      ),
      child: Stack(
        children: [
          Positioned(top: -140, right: -120, child: _Blob(size: 420, color: AppColors.primary.withValues(alpha: 0.35))),
          Positioned(bottom: -160, left: -140, child: _Blob(size: 460, color: AppColors.brandBlue.withValues(alpha: 0.22))),
          Positioned.fill(
            child: LayoutBuilder(
              builder: (context, box) => SingleChildScrollView(
                padding: const EdgeInsets.all(48),
                child: ConstrainedBox(
                  constraints: BoxConstraints(minHeight: (box.maxHeight - 96).clamp(0, double.infinity)),
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const Appear(delay: Duration(milliseconds: 120), child: _Laptop()),
                      const SizedBox(height: 36),
                      Appear(
                        delay: const Duration(milliseconds: 220),
                        child: Text('Know how your team is doing, every day.', textAlign: TextAlign.center, style: text.headlineSmall?.copyWith(fontWeight: FontWeight.w800, letterSpacing: -0.5)),
                      ),
                      const SizedBox(height: 10),
                      Appear(
                        delay: const Duration(milliseconds: 300),
                        child: Text('Attendance, tasks and efficiency scores for every branch, in one place.', textAlign: TextAlign.center, style: text.bodyMedium?.copyWith(color: context.colors.textSecondary)),
                      ),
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

/// A laptop showing a small dashboard (the picture of the Figma sign-in page), drawn with plain widgets.
class _Laptop extends StatelessWidget {
  const _Laptop();

  @override
  Widget build(BuildContext context) {
    const bars = [0.45, 0.7, 0.55, 0.85, 0.65, 0.9, 0.75];
    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 480),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: const Color(0xFF05080F),
              borderRadius: const BorderRadius.vertical(top: Radius.circular(16)),
              border: Border.all(color: const Color(0xFF2B3A63), width: 2),
              boxShadow: [BoxShadow(color: AppColors.primary.withValues(alpha: 0.35), blurRadius: 50, offset: const Offset(0, 20))],
            ),
            child: AspectRatio(
              aspectRatio: 16 / 10,
              child: Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(color: const Color(0xFF0D1730), borderRadius: BorderRadius.circular(8)),
                child: Row(
                  children: [
                    Expanded(
                      flex: 5,
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text('Avg. efficiency', style: TextStyle(fontSize: 11, color: Color(0xFF8FA0C8))),
                          const Text('86%', style: TextStyle(fontSize: 46, fontWeight: FontWeight.w800, height: 1.1)),
                          const Text('+4.2% this week', style: TextStyle(fontSize: 11, color: AppColors.accent)),
                          const Spacer(),
                          SizedBox(
                            height: 64,
                            child: Row(
                              crossAxisAlignment: CrossAxisAlignment.end,
                              children: [
                                for (final b in bars)
                                  Expanded(
                                    child: Padding(
                                      padding: const EdgeInsets.symmetric(horizontal: 3),
                                      child: FractionallySizedBox(heightFactor: b, child: DecoratedBox(decoration: BoxDecoration(color: AppColors.primary, borderRadius: BorderRadius.circular(3)))),
                                    ),
                                  ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      flex: 3,
                      child: Column(
                        children: [
                          for (final (label, v) in const [('Present', '110'), ('Tasks', '76%'), ('Alerts', '3')])
                            Container(
                              margin: const EdgeInsets.only(bottom: 8),
                              padding: const EdgeInsets.all(8),
                              decoration: BoxDecoration(color: const Color(0xFF16254A), borderRadius: BorderRadius.circular(8)),
                              child: Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [Text(label, style: const TextStyle(fontSize: 10, color: Color(0xFF8FA0C8))), Text(v, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w800))],
                              ),
                            ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
          Container(
            height: 12,
            margin: const EdgeInsets.symmetric(horizontal: 0),
            decoration: const BoxDecoration(
              gradient: LinearGradient(colors: [Color(0xFF3A4A75), Color(0xFF1B2644)]),
              borderRadius: BorderRadius.vertical(bottom: Radius.circular(14)),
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
