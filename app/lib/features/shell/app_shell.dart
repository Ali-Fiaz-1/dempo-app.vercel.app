import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/models.dart';
import '../../core/preferences.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../assistant/assistant_panel.dart';
import '../auth/auth_controller.dart';
import '../monitoring/view_banner.dart';
import '../notifications/notification_bell.dart';
import 'command_palette.dart';
import 'navigation.dart';

/// Role-based app shell (APP-01).
/// Desktop (900 px and up): sidebar that collapses to icons.
/// Tablet (700 to 1099 px): icon sidebar.
/// Phone: bottom bar with the main pages and a "More" sheet.
class AppShell extends ConsumerWidget {
  const AppShell({super.key, required this.location, required this.child});

  final String location;
  final Widget child;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authControllerProvider);
    if (auth is! Authenticated) return const SizedBox.shrink();
    final me = auth.me;
    final sections = sectionsFor(me);
    final current = navItemFor(location) ?? dashboardItem;
    final collapsed = ref.watch(sidebarCollapsedProvider);

    return _PaletteHotkey(
      child: Stack(children: [
        Positioned.fill(child: LayoutBuilder(
        builder: (context, constraints) {
          final width = constraints.maxWidth;
          final phone = width < 700;
          final content = Column(
            children: [
              _TopBar(me: me, current: current, phone: phone, location: location),
              const ViewBanner(),
              Expanded(
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    gradient: RadialGradient(center: const Alignment(1.0, -1.2), radius: 1.2, colors: [AppColors.primary.withValues(alpha: context.isDark ? 0.10 : 0.06), Colors.transparent]),
                  ),
                  child: AnimatedSwitcher(
                  duration: AppMotion.normal,
                  switchInCurve: AppMotion.curve,
                  transitionBuilder: (child, animation) => FadeTransition(
                    opacity: animation,
                    child: SlideTransition(
                      position: Tween(begin: const Offset(0, 0.012), end: Offset.zero).animate(animation),
                      child: child,
                    ),
                  ),
                  child: KeyedSubtree(key: ValueKey(location), child: child),
                ),
                ),
              ),
            ],
          );

          if (phone) {
            return Scaffold(
              body: SafeArea(bottom: false, child: content),
              bottomNavigationBar: _BottomBar(me: me, sections: sections, current: current),
            );
          }
          return Scaffold(
            body: Row(
              children: [
                _Sidebar(me: me, sections: sections, current: current, collapsed: width < 900 || collapsed, canExpand: width >= 900),
                Expanded(child: content),
              ],
            ),
          );
        },
        )),
        Positioned.fill(child: AssistantDock(location: location)),
      ]),
    );
  }
}

/// Ctrl+K (Cmd+K on Mac) opens the command palette, wherever the keyboard focus is.
class _PaletteHotkey extends StatefulWidget {
  const _PaletteHotkey({required this.child});

  final Widget child;

  @override
  State<_PaletteHotkey> createState() => _PaletteHotkeyState();
}

class _PaletteHotkeyState extends State<_PaletteHotkey> {
  static bool _open = false;

  @override
  void initState() {
    super.initState();
    HardwareKeyboard.instance.addHandler(_onKey);
  }

  @override
  void dispose() {
    HardwareKeyboard.instance.removeHandler(_onKey);
    super.dispose();
  }

  bool _onKey(KeyEvent event) {
    if (event is! KeyDownEvent || event.logicalKey != LogicalKeyboardKey.keyK) return false;
    final keyboard = HardwareKeyboard.instance;
    if (!keyboard.isControlPressed && !keyboard.isMetaPressed) return false;
    if (!_open && mounted) {
      _open = true;
      showCommandPalette(context).whenComplete(() => _open = false);
    }
    return true;
  }

  @override
  Widget build(BuildContext context) => widget.child;
}

class _Sidebar extends ConsumerWidget {
  const _Sidebar({required this.me, required this.sections, required this.current, required this.collapsed, required this.canExpand});

  final Me me;
  final List<NavSection> sections;
  final NavItem current;
  final bool collapsed;
  final bool canExpand;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    return AnimatedContainer(
      duration: AppMotion.normal,
      curve: AppMotion.curve,
      width: collapsed ? 76 : 260,
      decoration: BoxDecoration(
        gradient: LinearGradient(colors: [c.sidebar, Color.lerp(c.sidebar, AppColors.primary, context.isDark ? 0.07 : 0.035)!], begin: Alignment.topCenter, end: Alignment.bottomCenter),
        border: Border(right: BorderSide(color: c.border)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SizedBox(
            height: 64,
            child: Padding(
              padding: EdgeInsets.only(left: collapsed ? 0 : 18, right: collapsed ? 0 : 10),
              child: Row(
                mainAxisAlignment: collapsed ? MainAxisAlignment.center : MainAxisAlignment.start,
                children: [
                  BrandMark(size: 34, showName: !collapsed),
                  if (!collapsed && canExpand) ...[
                    const Spacer(),
                    IconButton(
                      tooltip: 'Collapse menu',
                      visualDensity: VisualDensity.compact,
                      onPressed: () => ref.read(sidebarCollapsedProvider.notifier).toggle(),
                      icon: Icon(Icons.menu_open_rounded, size: 20, color: c.textMuted),
                    ),
                  ],
                ],
              ),
            ),
          ),
          Divider(height: 1, indent: collapsed ? 14 : 18, endIndent: collapsed ? 14 : 18),
          Expanded(
            child: ListView(
              padding: EdgeInsets.symmetric(horizontal: collapsed ? 0 : 12, vertical: 8),
              children: [
                for (final section in sections) ...[
                  if (!collapsed)
                    Padding(
                      padding: const EdgeInsets.fromLTRB(10, 18, 10, 8),
                      child: Row(
                        children: [
                          Text(section.title.toUpperCase(), style: TextStyle(color: c.textMuted, fontSize: 10.5, letterSpacing: 1.4, fontWeight: FontWeight.w700)),
                          const SizedBox(width: 10),
                          Expanded(child: Container(height: 1, color: c.border.withValues(alpha: 0.6))),
                        ],
                      ),
                    )
                  else
                    Padding(padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 14), child: Container(height: 1, color: c.border.withValues(alpha: 0.6))),
                  for (final item in section.items) _SidebarTile(item: item, selected: item.path == current.path, collapsed: collapsed),
                ],
              ],
            ),
          ),
          if (canExpand && collapsed)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
              child: _SidebarButton(icon: Icons.menu_rounded, label: 'Expand menu', collapsed: true, onTap: () => ref.read(sidebarCollapsedProvider.notifier).toggle()),
            ),
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 4, 12, 14),
            child: _UserCard(me: me, collapsed: collapsed),
          ),
        ],
      ),
    );
  }
}

class _SidebarTile extends StatefulWidget {
  const _SidebarTile({required this.item, required this.selected, required this.collapsed});

  final NavItem item;
  final bool selected;
  final bool collapsed;

  @override
  State<_SidebarTile> createState() => _SidebarTileState();
}

class _SidebarTileState extends State<_SidebarTile> {
  bool _hover = false;

  /// Icon rail as in the Figma: a plain icon; the open page has a darker block and a blue bar on the left edge.
  Widget _rail(BuildContext context) {
    final c = context.colors;
    final selected = widget.selected;
    return Padding(
      padding: const EdgeInsets.only(bottom: 4),
      child: Stack(
        children: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 10),
            child: Material(
              color: selected ? AppColors.primary.withValues(alpha: 0.14) : Colors.transparent,
              borderRadius: BorderRadius.circular(AppRadius.md),
              child: InkWell(
                borderRadius: BorderRadius.circular(AppRadius.md),
                onTap: () => context.go(widget.item.path),
                child: SizedBox(
                  height: 48,
                  width: double.infinity,
                  child: Icon(selected ? widget.item.selectedIcon : widget.item.icon, size: 22, color: selected ? AppColors.primary : c.textSecondary),
                ),
              ),
            ),
          ),
          if (selected)
            Positioned(left: 0, top: 6, bottom: 6, child: Container(width: 4, decoration: const BoxDecoration(color: AppColors.primary, borderRadius: BorderRadius.horizontal(right: Radius.circular(4))))),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final item = widget.item;
    final selected = widget.selected;
    final color = selected ? Colors.white : (_hover ? c.textPrimary : c.textSecondary);
    final tile = widget.collapsed ? _rail(context) : MouseRegion(
      onEnter: (_) => setState(() => _hover = true),
      onExit: (_) => setState(() => _hover = false),
      // Only the slide is animated. A fading background made the selected tile pale with white text for a moment (light theme).
      child: AnimatedContainer(
        duration: AppMotion.fast,
        margin: const EdgeInsets.only(bottom: 3),
        transform: Matrix4.translationValues(_hover && !selected && !widget.collapsed ? 3 : 0, 0, 0),
        child: DecoratedBox(
        decoration: BoxDecoration(
          gradient: selected ? AppColors.brand : null,
          color: selected ? null : (_hover ? c.hover : Colors.transparent),
          borderRadius: BorderRadius.circular(AppRadius.md),
          boxShadow: selected ? [BoxShadow(color: AppColors.primary.withValues(alpha: 0.35), blurRadius: 14, offset: const Offset(0, 5))] : null,
        ),
        child: Material(
          type: MaterialType.transparency,
          child: InkWell(
            borderRadius: BorderRadius.circular(AppRadius.md),
            // The tile paints its own hover colour. The default white hover layer hid the blue tile and its white text in the light theme.
            hoverColor: Colors.transparent,
            focusColor: Colors.transparent,
            highlightColor: Colors.transparent,
            splashColor: AppColors.primary.withValues(alpha: 0.10),
            onTap: () => context.go(item.path),
            child: SizedBox(
              height: 44,
              child: Row(
                mainAxisAlignment: widget.collapsed ? MainAxisAlignment.center : MainAxisAlignment.start,
                children: [
                  if (!widget.collapsed) const SizedBox(width: 7),
                  AnimatedContainer(
                    duration: AppMotion.fast,
                    width: 30,
                    height: 30,
                    decoration: BoxDecoration(
                      color: selected ? Colors.white.withValues(alpha: 0.20) : (_hover ? AppColors.primary.withValues(alpha: 0.14) : c.surfaceHigh.withValues(alpha: context.isDark ? 0.7 : 1)),
                      borderRadius: BorderRadius.circular(9),
                    ),
                    child: Icon(selected ? item.selectedIcon : item.icon, color: selected ? Colors.white : (_hover ? AppColors.primary : c.textSecondary), size: 17),
                  ),
                  if (!widget.collapsed) ...[
                    const SizedBox(width: 11),
                    Expanded(
                      child: Text(
                        item.label,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                            color: color,
                            fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
                            fontSize: 14),
                      ),
                    ),
                    if (!item.ready)
                      Padding(
                        padding: const EdgeInsets.only(right: 10),
                        child: Text('Soon', style: TextStyle(color: c.textMuted, fontSize: 11)),
                      ),
                  ],
                ],
              ),
            ),
          ),
        ),
        ),
      ),
    );
    return Semantics(
      selected: selected,
      button: true,
      label: item.label,
      child: widget.collapsed ? Tooltip(message: item.label, preferBelow: false, child: tile) : tile,
    );
  }
}

class _SidebarButton extends StatelessWidget {
  const _SidebarButton({required this.icon, required this.label, required this.collapsed, required this.onTap});

  final IconData icon;
  final String label;
  final bool collapsed;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final button = InkWell(
      borderRadius: BorderRadius.circular(AppRadius.md),
      onTap: onTap,
      child: SizedBox(
        height: 36,
        child: Row(
          mainAxisAlignment: collapsed ? MainAxisAlignment.center : MainAxisAlignment.start,
          children: [
            if (!collapsed) const SizedBox(width: 12),
            Icon(icon, size: 18, color: c.textMuted),
            if (!collapsed) ...[const SizedBox(width: 12), Text(label, style: TextStyle(color: c.textMuted, fontSize: 13))],
          ],
        ),
      ),
    );
    return collapsed ? Tooltip(message: 'Expand menu', child: button) : button;
  }
}

class _UserCard extends StatelessWidget {
  const _UserCard({required this.me, required this.collapsed});

  final Me me;
  final bool collapsed;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    if (collapsed) {
      return Tooltip(
        message: '${me.fullName} · ${me.role.name}',
        child: InkWell(
          customBorder: const CircleBorder(),
          onTap: () => context.go('/profile'),
          child: Center(child: AppAvatar(name: me.fullName, url: me.avatarUrl, size: 36)),
        ),
      );
    }
    return Container(
      decoration: BoxDecoration(
        color: c.surface,
        borderRadius: BorderRadius.circular(AppRadius.lg),
        border: Border.all(color: c.border),
      ),
      child: Material(
        type: MaterialType.transparency,
        child: InkWell(
          borderRadius: BorderRadius.circular(AppRadius.lg),
          onTap: () => context.go('/profile'),
          child: Padding(
            padding: const EdgeInsets.all(10),
            child: Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(2),
                  decoration: const BoxDecoration(shape: BoxShape.circle, gradient: AppColors.brand),
                  child: AppAvatar(name: me.fullName, url: me.avatarUrl, size: 34),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(me.fullName, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                      const SizedBox(height: 2),
                      Text(me.role.name, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(color: AppColors.primary, fontSize: 11.5, fontWeight: FontWeight.w600)),
                    ],
                  ),
                ),
                Icon(Icons.chevron_right_rounded, size: 18, color: c.textMuted),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _TopBar extends ConsumerWidget {
  const _TopBar({required this.me, required this.current, required this.phone, required this.location});

  final String location;
  final Me me;
  final NavItem current;
  final bool phone;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    final brightness = Theme.of(context).brightness;
    return Container(
      height: 64,
      padding: EdgeInsets.symmetric(horizontal: phone ? 12 : 24),
      decoration: BoxDecoration(color: c.background, border: Border(bottom: BorderSide(color: c.border))),
      child: Row(
        children: [
          if (phone) ...[const BrandMark(size: 28), const Spacer()],
          // Breadcrumb: the page header below carries the big title. On a phone the title is shown only once, in the page.
          if (!phone) Expanded(
            child: Text.rich(
              TextSpan(
                children: [
                  if (!phone && MediaQuery.sizeOf(context).width >= 1250 && sectionOf(current) != null) ...[
                    TextSpan(text: sectionOf(current), style: TextStyle(color: c.textMuted)),
                    TextSpan(text: '  ›  ', style: TextStyle(color: c.textMuted)),
                  ],
                  TextSpan(text: current.label, style: TextStyle(color: c.textPrimary, fontWeight: FontWeight.w600)),
                ],
              ),
              overflow: TextOverflow.ellipsis,
              style: TextStyle(fontSize: phone ? 17 : 14),
            ),
          ),
          if (phone)
            IconButton(tooltip: 'Search', onPressed: () => showCommandPalette(context), icon: const Icon(Icons.search_rounded))
          else
            _SearchButton(onTap: () => showCommandPalette(context)),
          IconButton(tooltip: 'Ask the DEMPO assistant', onPressed: () => ref.read(assistantOpenProvider.notifier).toggle(), icon: const Icon(Icons.support_agent_rounded)),
          const SizedBox(width: 4),
          if (!phone && me.branch != null)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 4),
              child: Chip(
                avatar: Icon(Icons.location_on_outlined, size: 16, color: c.textSecondary),
                label: Text(me.role.scope == 'all' ? 'All branches' : me.branch!.name),
                visualDensity: VisualDensity.compact,
              ),
            ),
          IconButton(
            tooltip: brightness == Brightness.dark ? 'Light theme' : 'Dark theme',
            onPressed: () => ref.read(themeModeProvider.notifier).toggle(brightness),
            icon: AnimatedSwitcher(
              duration: AppMotion.normal,
              transitionBuilder: (child, a) =>
                  RotationTransition(turns: Tween(begin: 0.75, end: 1.0).animate(a), child: FadeTransition(opacity: a, child: child)),
              child: Icon(
                brightness == Brightness.dark ? Icons.light_mode_outlined : Icons.dark_mode_outlined,
                key: ValueKey(brightness),
              ),
            ),
          ),
          const NotificationBell(),
          const SizedBox(width: 6),
          _AccountMenu(me: me),
        ],
      ),
    );
  }
}

class _SearchButton extends StatelessWidget {
  const _SearchButton({required this.onTap});

  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Semantics(
      button: true,
      label: 'Search, Control K',
      child: Material(
        color: c.surfaceHigh,
        borderRadius: BorderRadius.circular(AppRadius.md),
        child: InkWell(
          borderRadius: BorderRadius.circular(AppRadius.md),
          onTap: onTap,
          child: Container(
            width: 260,
            height: 38,
            padding: const EdgeInsets.symmetric(horizontal: 12),
            decoration: BoxDecoration(borderRadius: BorderRadius.circular(AppRadius.md), border: Border.all(color: c.border)),
            child: Row(
              children: [
                Icon(Icons.search_rounded, size: 18, color: c.textMuted),
                const SizedBox(width: 8),
                Expanded(child: Text('Search…', style: TextStyle(color: c.textMuted, fontSize: 14))),
                const KeyHint('Ctrl K'),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _AccountMenu extends ConsumerWidget {
  const _AccountMenu({required this.me});

  final Me me;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    final mode = ref.watch(themeModeProvider);
    return PopupMenuButton<String>(
      tooltip: 'Account',
      offset: const Offset(0, 48),
      onSelected: (value) async {
        switch (value) {
          case 'profile':
            context.go('/profile');
          case 'light':
            ref.read(themeModeProvider.notifier).set(ThemeMode.light);
          case 'dark':
            ref.read(themeModeProvider.notifier).set(ThemeMode.dark);
          case 'system':
            ref.read(themeModeProvider.notifier).set(ThemeMode.system);
          case 'logout':
            await ref.read(authControllerProvider.notifier).logout();
        }
      },
      itemBuilder: (_) => [
        PopupMenuItem(
          enabled: false,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(me.fullName, style: TextStyle(color: c.textPrimary, fontWeight: FontWeight.w600)),
              Text(me.email, style: TextStyle(color: c.textSecondary, fontSize: 12)),
              const SizedBox(height: 6),
              AppBadge(me.role.name, color: AppColors.primary, dot: false),
            ],
          ),
        ),
        const PopupMenuDivider(),
        const PopupMenuItem(value: 'profile', child: _MenuRow(Icons.person_outline_rounded, 'My profile')),
        const PopupMenuDivider(),
        PopupMenuItem(value: 'light', child: _MenuRow(Icons.light_mode_outlined, 'Light theme', checked: mode == ThemeMode.light)),
        PopupMenuItem(value: 'dark', child: _MenuRow(Icons.dark_mode_outlined, 'Dark theme', checked: mode == ThemeMode.dark)),
        PopupMenuItem(value: 'system', child: _MenuRow(Icons.contrast_rounded, 'Same as device', checked: mode == ThemeMode.system)),
        const PopupMenuDivider(),
        const PopupMenuItem(value: 'logout', child: _MenuRow(Icons.logout_rounded, 'Sign out')),
      ],
      child: AppAvatar(name: me.fullName, url: me.avatarUrl, size: 36),
    );
  }
}

class _MenuRow extends StatelessWidget {
  const _MenuRow(this.icon, this.label, {this.checked = false});

  final IconData icon;
  final String label;
  final bool checked;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Row(
      children: [
        Icon(icon, size: 18, color: c.textSecondary),
        const SizedBox(width: 12),
        Expanded(child: Text(label)),
        if (checked) const Icon(Icons.check_rounded, size: 18, color: AppColors.primary),
      ],
    );
  }
}

class _BottomBar extends StatelessWidget {
  const _BottomBar({required this.me, required this.sections, required this.current});

  final Me me;
  final List<NavSection> sections;
  final NavItem current;

  /// The pages that get their own button on phones, in this order when the user can see them.
  static const _phonePriority = ['/dashboard', '/attendance', '/tasks', '/employees', '/leave', '/branches'];

  @override
  Widget build(BuildContext context) {
    final visible = sections.expand((s) => s.items).toList();
    final main = <NavItem>[
      for (final path in _phonePriority) ...visible.where((i) => i.path == path),
    ].take(3).toList();
    final index = main.indexWhere((i) => i.path == current.path);
    return NavigationBar(
      selectedIndex: index < 0 ? main.length : index,
      onDestinationSelected: (i) {
        if (i < main.length) {
          context.go(main[i].path);
        } else {
          _showMore(context, visible);
        }
      },
      destinations: [
        for (final item in main) NavigationDestination(icon: Icon(item.icon), selectedIcon: Icon(item.selectedIcon), label: item.label),
        const NavigationDestination(icon: Icon(Icons.menu_rounded), label: 'More'),
      ],
    );
  }

  void _showMore(BuildContext context, List<NavItem> visible) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (sheet) => SafeArea(
        child: ConstrainedBox(
          constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(sheet).height * 0.8),
          child: ListView(
            shrinkWrap: true,
            padding: const EdgeInsets.fromLTRB(12, 0, 12, 16),
            children: [
              for (final section in sections) ...[
                Padding(
                  padding: const EdgeInsets.fromLTRB(12, 12, 12, 4),
                  child:
                      Text(section.title.toUpperCase(), style: TextStyle(fontSize: 11, letterSpacing: 1.1, color: sheet.colors.textMuted)),
                ),
                for (final item in section.items)
                  ListTile(
                    leading: Icon(item.icon),
                    title: Text(item.label),
                    trailing: item.ready ? null : Text('Soon', style: TextStyle(color: sheet.colors.textMuted, fontSize: 12)),
                    selected: item.path == current.path,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
                    onTap: () {
                      Navigator.of(sheet).pop();
                      context.go(item.path);
                    },
                  ),
              ],
              const Divider(),
              ListTile(
                leading: const Icon(Icons.person_outline_rounded),
                title: const Text('My profile'),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
                onTap: () {
                  Navigator.of(sheet).pop();
                  context.go('/profile');
                },
              ),
            ],
          ),
        ),
      ),
    );
  }
}
