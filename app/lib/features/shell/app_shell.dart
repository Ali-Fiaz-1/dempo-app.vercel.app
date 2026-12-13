import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';

class _NavItem {
  const _NavItem(this.label, this.path, this.icon, this.selectedIcon, [this.permissions]);

  final String label;
  final String path;
  final IconData icon;
  final IconData selectedIcon;
  final List<String>? permissions; // null = everyone

  bool visibleFor(Me me) => permissions == null || me.canAny(permissions!);
}

const _items = [
  _NavItem('Dashboard', '/dashboard', Icons.space_dashboard_outlined, Icons.space_dashboard_rounded),
  _NavItem('Branches', '/branches', Icons.apartment_outlined, Icons.apartment_rounded, Perm.anyBranches),
  _NavItem('Employees', '/employees', Icons.groups_outlined, Icons.groups_rounded, Perm.anyEmployees),
  _NavItem('My profile', '/profile', Icons.person_outline_rounded, Icons.person_rounded),
];

/// Role-based navigation shell (APP-01): sidebar on desktop, rail on tablet, bottom bar on phone.
class AppShell extends ConsumerWidget {
  const AppShell({super.key, required this.location, required this.child});

  final String location;
  final Widget child;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authControllerProvider);
    if (auth is! Authenticated) return const SizedBox.shrink();
    final me = auth.me;
    final items = _items.where((i) => i.visibleFor(me)).toList();
    final selected = items.indexWhere((i) => location.startsWith(i.path)).clamp(0, items.length - 1);
    void go(int index) => context.go(items[index].path);

    return LayoutBuilder(
      builder: (context, constraints) {
        final width = constraints.maxWidth;
        final content = Column(
          children: [
            _TopBar(me: me, title: items[selected].label, showBrand: width < 700),
            const Divider(),
            Expanded(child: child),
          ],
        );

        if (width >= 1100) {
          return Scaffold(
            body: Row(
              children: [
                _Sidebar(items: items, selected: selected, onSelect: go, me: me),
                const VerticalDivider(width: 1, color: AppColors.border),
                Expanded(child: content),
              ],
            ),
          );
        }
        if (width >= 700) {
          return Scaffold(
            body: Row(
              children: [
                NavigationRail(
                  selectedIndex: selected,
                  onDestinationSelected: go,
                  labelType: NavigationRailLabelType.all,
                  leading: const Padding(padding: EdgeInsets.symmetric(vertical: 12), child: BrandMark(size: 36, showName: false)),
                  destinations: [
                    for (final item in items)
                      NavigationRailDestination(
                        icon: Icon(item.icon),
                        selectedIcon: Icon(item.selectedIcon),
                        label: Text(item.label),
                      ),
                  ],
                ),
                const VerticalDivider(width: 1, color: AppColors.border),
                Expanded(child: content),
              ],
            ),
          );
        }
        return Scaffold(
          body: SafeArea(bottom: false, child: content),
          bottomNavigationBar: NavigationBar(
            selectedIndex: selected,
            onDestinationSelected: go,
            destinations: [
              for (final item in items)
                NavigationDestination(icon: Icon(item.icon), selectedIcon: Icon(item.selectedIcon), label: item.label),
            ],
          ),
        );
      },
    );
  }
}

class _Sidebar extends StatelessWidget {
  const _Sidebar({required this.items, required this.selected, required this.onSelect, required this.me});

  final List<_NavItem> items;
  final int selected;
  final ValueChanged<int> onSelect;
  final Me me;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 252,
      color: AppColors.sidebar,
      padding: const EdgeInsets.fromLTRB(16, 22, 16, 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Padding(padding: EdgeInsets.only(left: 6), child: BrandMark(size: 36)),
          const SizedBox(height: 30),
          const Padding(
            padding: EdgeInsets.only(left: 10, bottom: 8),
            child: Text('MENU', style: TextStyle(color: AppColors.textMuted, fontSize: 11, letterSpacing: 1.2)),
          ),
          for (var i = 0; i < items.length; i++)
            Padding(
              padding: const EdgeInsets.only(bottom: 4),
              child: _SidebarTile(item: items[i], selected: i == selected, onTap: () => onSelect(i)),
            ),
          const Spacer(),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: AppColors.surface,
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: AppColors.border),
            ),
            child: Row(
              children: [
                AppAvatar(name: me.fullName, url: me.avatarUrl, size: 36),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(me.fullName, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600)),
                      Text(me.role.name, style: const TextStyle(color: AppColors.textSecondary, fontSize: 12)),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _SidebarTile extends StatelessWidget {
  const _SidebarTile({required this.item, required this.selected, required this.onTap});

  final _NavItem item;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final color = selected ? Colors.white : AppColors.textSecondary;
    return Material(
      color: selected ? AppColors.primary : Colors.transparent,
      borderRadius: BorderRadius.circular(10),
      child: InkWell(
        borderRadius: BorderRadius.circular(10),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 11),
          child: Row(
            children: [
              Icon(selected ? item.selectedIcon : item.icon, color: color, size: 21),
              const SizedBox(width: 12),
              Text(item.label, style: TextStyle(color: color, fontWeight: selected ? FontWeight.w600 : FontWeight.w500)),
            ],
          ),
        ),
      ),
    );
  }
}

class _TopBar extends ConsumerWidget {
  const _TopBar({required this.me, required this.title, required this.showBrand});

  final Me me;
  final String title;
  final bool showBrand;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Container(
      height: 64,
      padding: const EdgeInsets.symmetric(horizontal: 20),
      child: Row(
        children: [
          if (showBrand) ...[const BrandMark(size: 30, showName: false), const SizedBox(width: 12)],
          Expanded(
            child: Text(title, style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w600)),
          ),
          if (me.branch != null && !showBrand)
            Padding(
              padding: const EdgeInsets.only(right: 12),
              child: Chip(
                avatar: const Icon(Icons.location_on_outlined, size: 16, color: AppColors.textSecondary),
                label: Text(me.role.scope == 'all' ? 'All branches' : me.branch!.name),
                backgroundColor: AppColors.surface,
                side: const BorderSide(color: AppColors.border),
              ),
            ),
          PopupMenuButton<String>(
            tooltip: 'Account',
            offset: const Offset(0, 48),
            onSelected: (value) async {
              if (value == 'profile') context.go('/profile');
              if (value == 'logout') await ref.read(authControllerProvider.notifier).logout();
            },
            itemBuilder: (_) => [
              PopupMenuItem(
                enabled: false,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(me.fullName, style: const TextStyle(color: AppColors.textPrimary, fontWeight: FontWeight.w600)),
                    Text(me.email, style: const TextStyle(color: AppColors.textSecondary, fontSize: 12)),
                  ],
                ),
              ),
              const PopupMenuDivider(),
              const PopupMenuItem(value: 'profile', child: ListTile(leading: Icon(Icons.person_outline), title: Text('My profile'), dense: true)),
              const PopupMenuItem(value: 'logout', child: ListTile(leading: Icon(Icons.logout), title: Text('Sign out'), dense: true)),
            ],
            child: AppAvatar(name: me.fullName, url: me.avatarUrl, size: 38),
          ),
        ],
      ),
    );
  }
}
