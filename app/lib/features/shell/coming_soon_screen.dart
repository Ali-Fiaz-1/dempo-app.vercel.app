import 'package:material_ui/material_ui.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'navigation.dart';

/// Placeholder for a page that a later roadmap part builds. Says what it will do and when.
class ComingSoonScreen extends StatelessWidget {
  const ComingSoonScreen({super.key, required this.item});

  final NavItem item;

  @override
  Widget build(BuildContext context) {
    return EmptyState(
      icon: item.selectedIcon,
      title: '${item.label} is on its way',
      message: [
        if (item.description != null) item.description!,
        'This page is built in ${item.comingIn} of the roadmap.',
      ].join('\n\n'),
      action: Wrap(
        spacing: AppSpace.sm,
        children: [
          FilledButton.icon(
            onPressed: () => context.go('/dashboard'),
            icon: const Icon(Icons.space_dashboard_outlined, size: 18),
            label: const Text('Go to dashboard'),
          ),
        ],
      ),
    );
  }
}
