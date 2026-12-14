import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/preferences.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import '../employees/employees_api.dart';
import 'navigation.dart';

/// One result in the command palette.
class PaletteCommand {
  const PaletteCommand({required this.group, required this.label, required this.icon, required this.run, this.hint});

  final String group;
  final String label;
  final String? hint;
  final IconData icon;
  final void Function(BuildContext context, WidgetRef ref) run;
}

/// Pages and actions that match [query], for this user. People are searched separately (they need the API).
List<PaletteCommand> paletteCommands(Me me, String query, {required Brightness showing}) {
  final q = query.trim().toLowerCase();
  final pages = [
    for (final item in [...navSections.expand((s) => s.items), notificationsItem, profileItem])
      if (item.visibleFor(me) && item.matches(q))
        PaletteCommand(
          group: 'Pages',
          label: item.label,
          hint: item.ready ? null : 'Coming in ${item.comingIn}',
          icon: item.icon,
          run: (context, _) => context.go(item.path),
        ),
  ];
  final themeLabel = showing == Brightness.dark ? 'Switch to light theme' : 'Switch to dark theme';
  final actions = [
    PaletteCommand(
      group: 'Actions',
      label: themeLabel,
      icon: showing == Brightness.dark ? Icons.light_mode_outlined : Icons.dark_mode_outlined,
      run: (_, ref) => ref.read(themeModeProvider.notifier).toggle(showing),
    ),
    PaletteCommand(
      group: 'Actions',
      label: 'Collapse or expand the menu',
      icon: Icons.view_sidebar_outlined,
      run: (_, ref) => ref.read(sidebarCollapsedProvider.notifier).toggle(),
    ),
    PaletteCommand(
      group: 'Actions',
      label: 'Sign out',
      icon: Icons.logout_rounded,
      run: (_, ref) => ref.read(authControllerProvider.notifier).logout(),
    ),
  ].where((a) => q.isEmpty || a.label.toLowerCase().contains(q) || (q == 'theme' && a.label.contains('theme')));
  return [...pages, ...actions];
}

Future<void> showCommandPalette(BuildContext context) {
  return showGeneralDialog(
    context: context,
    barrierDismissible: true,
    barrierLabel: 'Close search',
    barrierColor: Colors.black.withValues(alpha: 0.45),
    transitionDuration: AppMotion.fast,
    pageBuilder: (_, __, ___) => const _CommandPalette(),
    transitionBuilder: (_, animation, __, child) {
      final curved = CurvedAnimation(parent: animation, curve: AppMotion.curve);
      return FadeTransition(
        opacity: curved,
        child: ScaleTransition(scale: Tween(begin: 0.97, end: 1.0).animate(curved), child: child),
      );
    },
  );
}

class _CommandPalette extends ConsumerStatefulWidget {
  const _CommandPalette();

  @override
  ConsumerState<_CommandPalette> createState() => _CommandPaletteState();
}

class _CommandPaletteState extends ConsumerState<_CommandPalette> {
  final _input = TextEditingController();
  final _scroll = ScrollController();
  Timer? _debounce;
  int _selected = 0;
  List<PaletteCommand> _people = [];
  bool _searchingPeople = false;

  @override
  void dispose() {
    _debounce?.cancel();
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Me? get _me => switch (ref.read(authControllerProvider)) { Authenticated(:final me) => me, _ => null };

  void _onChanged(String value) {
    setState(() => _selected = 0);
    _debounce?.cancel();
    final me = _me;
    if (me == null || !me.canAny(Perm.anyEmployees) || value.trim().length < 2) {
      setState(() => _people = []);
      return;
    }
    _debounce = Timer(const Duration(milliseconds: 250), () => _searchPeople(value.trim()));
  }

  Future<void> _searchPeople(String query) async {
    setState(() => _searchingPeople = true);
    try {
      final result = await EmployeesApi(ref.read(apiClientProvider)).list(EmployeeQuery(search: query));
      if (!mounted || _input.text.trim() != query) return;
      setState(() {
        _people = [
          for (final e in result.items.take(5))
            PaletteCommand(
              group: 'People',
              label: e.fullName,
              hint: [e.code, e.branch.name].join(' · '),
              icon: Icons.person_outline_rounded,
              run: (context, _) => context.go(Uri(path: '/employees', queryParameters: {'q': e.fullName}).toString()),
            ),
        ];
      });
    } catch (_) {
      if (mounted) setState(() => _people = []);
    } finally {
      if (mounted) setState(() => _searchingPeople = false);
    }
  }

  List<PaletteCommand> _results(Me me) =>
      [...paletteCommands(me, _input.text, showing: Theme.of(context).brightness), ..._people];

  void _run(PaletteCommand command) {
    final router = GoRouter.of(context);
    Navigator.of(context).pop();
    command.run(router.routerDelegate.navigatorKey.currentContext ?? context, ref);
  }

  KeyEventResult _onKey(FocusNode _, KeyEvent event, List<PaletteCommand> results) {
    if (event is! KeyDownEvent && event is! KeyRepeatEvent) return KeyEventResult.ignored;
    if (event.logicalKey == LogicalKeyboardKey.arrowDown) {
      setState(() => _selected = results.isEmpty ? 0 : (_selected + 1) % results.length);
      _reveal();
      return KeyEventResult.handled;
    }
    if (event.logicalKey == LogicalKeyboardKey.arrowUp) {
      setState(() => _selected = results.isEmpty ? 0 : (_selected - 1 + results.length) % results.length);
      _reveal();
      return KeyEventResult.handled;
    }
    if (event.logicalKey == LogicalKeyboardKey.enter && results.isNotEmpty) {
      _run(results[_selected.clamp(0, results.length - 1)]);
      return KeyEventResult.handled;
    }
    return KeyEventResult.ignored;
  }

  void _reveal() {
    if (!_scroll.hasClients) return;
    const rowHeight = 44.0;
    final target = (_selected * rowHeight) - 120;
    _scroll.animateTo(target.clamp(0, _scroll.position.maxScrollExtent), duration: AppMotion.fast, curve: AppMotion.curve);
  }

  @override
  Widget build(BuildContext context) {
    final me = _me;
    if (me == null) return const SizedBox.shrink();
    final c = context.colors;
    final results = _results(me);
    final width = MediaQuery.sizeOf(context).width;

    final rows = <Widget>[];
    String? group;
    for (var i = 0; i < results.length; i++) {
      final r = results[i];
      if (r.group != group) {
        group = r.group;
        rows.add(Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
          child: Text(group.toUpperCase(), style: TextStyle(fontSize: 11, letterSpacing: 1, color: c.textMuted, fontWeight: FontWeight.w600)),
        ));
      }
      rows.add(_PaletteRow(command: r, selected: i == _selected, onTap: () => _run(r), onHover: () => setState(() => _selected = i)));
    }

    return Align(
      alignment: const Alignment(0, -0.55),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Material(
          color: c.surface,
          elevation: 24,
          shadowColor: Colors.black.withValues(alpha: 0.5),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.xl), side: BorderSide(color: c.border)),
          clipBehavior: Clip.antiAlias,
          child: SizedBox(
            width: width < 640 ? width - 32 : 600,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Focus(
                  onKeyEvent: (node, event) => _onKey(node, event, results),
                  child: TextField(
                    controller: _input,
                    autofocus: true,
                    onChanged: _onChanged,
                    style: const TextStyle(fontSize: 16),
                    decoration: InputDecoration(
                      hintText: 'Search pages, people and actions',
                      prefixIcon: const Icon(Icons.search_rounded),
                      suffixIcon: _searchingPeople
                          ? const Padding(
                              padding: EdgeInsets.all(14),
                              child: SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2)),
                            )
                          : const Padding(padding: EdgeInsets.all(12), child: KeyHint('Esc')),
                      filled: false,
                      border: InputBorder.none,
                      enabledBorder: InputBorder.none,
                      focusedBorder: InputBorder.none,
                      contentPadding: const EdgeInsets.symmetric(vertical: 18),
                    ),
                  ),
                ),
                Divider(color: c.border),
                ConstrainedBox(
                  constraints: const BoxConstraints(maxHeight: 380),
                  child: results.isEmpty
                      ? const EmptyState(compact: true, icon: Icons.search_off_rounded, title: 'No matches', message: 'Try a page name, a person or "theme".')
                      : ListView(controller: _scroll, shrinkWrap: true, padding: const EdgeInsets.only(bottom: 8), children: rows),
                ),
                if (width >= 640)
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                    decoration: BoxDecoration(border: Border(top: BorderSide(color: c.border))),
                    child: Row(
                      children: [
                        const KeyHint('↑↓'),
                        Text('  to move   ', style: TextStyle(color: c.textMuted, fontSize: 12)),
                        const KeyHint('Enter'),
                        Text('  to open', style: TextStyle(color: c.textMuted, fontSize: 12)),
                      ],
                    ),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _PaletteRow extends StatelessWidget {
  const _PaletteRow({required this.command, required this.selected, required this.onTap, required this.onHover});

  final PaletteCommand command;
  final bool selected;
  final VoidCallback onTap;
  final VoidCallback onHover;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return MouseRegion(
      onEnter: (_) => onHover(),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 8),
        child: Material(
          color: selected ? AppColors.primary.withValues(alpha: 0.12) : Colors.transparent,
          borderRadius: BorderRadius.circular(AppRadius.md),
          child: InkWell(
            borderRadius: BorderRadius.circular(AppRadius.md),
            onTap: onTap,
            child: SizedBox(
              height: 44,
              child: Row(
                children: [
                  const SizedBox(width: 10),
                  Icon(command.icon, size: 19, color: selected ? AppColors.primary : c.textSecondary),
                  const SizedBox(width: 12),
                  Expanded(child: Text(command.label, overflow: TextOverflow.ellipsis, style: TextStyle(color: c.textPrimary))),
                  if (command.hint != null)
                    Padding(
                      padding: const EdgeInsets.only(left: 8),
                      child: Text(command.hint!, style: TextStyle(color: c.textMuted, fontSize: 12)),
                    ),
                  if (selected) ...[const SizedBox(width: 8), Icon(Icons.keyboard_return_rounded, size: 16, color: c.textMuted)],
                  const SizedBox(width: 12),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
