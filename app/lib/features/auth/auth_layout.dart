import 'package:material_ui/material_ui.dart';

import '../../core/config.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';

/// Two-column layout for the login screens: brand panel on wide screens, form on the right.
class AuthLayout extends StatelessWidget {
  const AuthLayout({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: LayoutBuilder(
        builder: (context, constraints) {
          final wide = constraints.maxWidth >= 960;
          final form = Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(24),
              child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 420), child: child),
            ),
          );
          if (!wide) return SafeArea(child: form);
          return Row(
            children: [
              Expanded(flex: 5, child: Theme(data: buildDarkTheme(), child: const _BrandPanel())),
              Expanded(flex: 4, child: form),
            ],
          );
        },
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
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          colors: [Color(0xFF14204A), Color(0xFF0B1120)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
      ),
      padding: const EdgeInsets.all(56),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const BrandMark(size: 44),
          const Spacer(),
          Text(
            'Manage your team\nsimply, in every branch.',
            style: text.displaySmall?.copyWith(fontWeight: FontWeight.w800, height: 1.15),
          ),
          const SizedBox(height: 16),
          Text(
            AppConfig.appFullName,
            style: text.titleMedium?.copyWith(color: context.colors.textSecondary),
          ),
          const SizedBox(height: 36),
          for (final (icon, label) in _features)
            Padding(
              padding: const EdgeInsets.only(bottom: 16),
              child: Row(
                children: [
                  Container(
                    width: 38,
                    height: 38,
                    decoration: BoxDecoration(
                      color: AppColors.primary.withValues(alpha: 0.16),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Icon(icon, color: AppColors.primary, size: 20),
                  ),
                  const SizedBox(width: 14),
                  Expanded(child: Text(label, style: text.bodyLarge)),
                ],
              ),
            ),
          const Spacer(),
          Text('© 2026 DEMPO', style: text.bodySmall?.copyWith(color: context.colors.textMuted)),
        ],
      ),
    );
  }
}
