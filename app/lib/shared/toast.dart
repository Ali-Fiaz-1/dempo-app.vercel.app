import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';

enum ToastKind { success, error, info, warning }

/// Small messages that slide in and leave by themselves.
/// Top right on desktop, bottom centre on phones. Up to 3 at a time.
class AppToast {
  static OverlayEntry? _entry;
  static OverlayState? _host;
  static final _toasts = ValueNotifier<List<_ToastData>>([]);
  static int _nextId = 0;

  static void show(BuildContext context, String message, {ToastKind kind = ToastKind.info, String? title, Duration? duration}) {
    final overlay = Overlay.maybeOf(context, rootOverlay: true);
    if (overlay == null) return;
    // One host per overlay. (An entry is not "mounted" until the next frame, so track the overlay itself.)
    if (_entry == null || !identical(_host, overlay) || !overlay.mounted) {
      _entry = OverlayEntry(builder: (_) => const _ToastHost());
      _host = overlay;
      overlay.insert(_entry!);
    }
    final toast = _ToastData(_nextId++, kind, title, message);
    final list = [..._toasts.value, toast];
    _toasts.value = list.length > 3 ? list.sublist(list.length - 3) : list;
    Timer(duration ?? (kind == ToastKind.error ? const Duration(seconds: 6) : const Duration(milliseconds: 3500)), () => dismiss(toast.id));
  }

  static void dismiss(int id) => _toasts.value = _toasts.value.where((t) => t.id != id).toList();

  @visibleForTesting
  static List<String> get visibleMessages => _toasts.value.map((t) => t.message).toList();

  @visibleForTesting
  static void reset() {
    _toasts.value = [];
    _entry = null;
    _host = null;
  }
}

class _ToastData {
  _ToastData(this.id, this.kind, this.title, this.message);

  final int id;
  final ToastKind kind;
  final String? title;
  final String message;
}

class _ToastHost extends StatelessWidget {
  const _ToastHost();

  @override
  Widget build(BuildContext context) {
    final phone = MediaQuery.sizeOf(context).width < 700;
    return ValueListenableBuilder<List<_ToastData>>(
      valueListenable: AppToast._toasts,
      builder: (context, toasts, _) {
        final column = Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: phone ? CrossAxisAlignment.center : CrossAxisAlignment.end,
          children: [for (final t in toasts) _ToastCard(key: ValueKey(t.id), data: t)],
        );
        return Positioned(
          top: phone ? null : 76,
          right: phone ? 12 : 20,
          left: phone ? 12 : null,
          bottom: phone ? 86 : null,
          child: SafeArea(child: Material(type: MaterialType.transparency, child: column)),
        );
      },
    );
  }
}

class _ToastCard extends StatefulWidget {
  const _ToastCard({super.key, required this.data});

  final _ToastData data;

  @override
  State<_ToastCard> createState() => _ToastCardState();
}

class _ToastCardState extends State<_ToastCard> with SingleTickerProviderStateMixin {
  late final _controller = AnimationController(vsync: this, duration: AppMotion.normal)..forward();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  (IconData, Color) get _style => switch (widget.data.kind) {
        ToastKind.success => (Icons.check_circle_rounded, AppColors.accent),
        ToastKind.error => (Icons.error_rounded, AppColors.danger),
        ToastKind.warning => (Icons.warning_amber_rounded, AppColors.warning),
        ToastKind.info => (Icons.info_rounded, AppColors.info),
      };

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final (icon, color) = _style;
    final curved = CurvedAnimation(parent: _controller, curve: AppMotion.curve);
    return FadeTransition(
      opacity: curved,
      child: SlideTransition(
        position: Tween(begin: const Offset(0, -0.25), end: Offset.zero).animate(curved),
        child: Container(
          margin: const EdgeInsets.only(bottom: AppSpace.sm),
          constraints: const BoxConstraints(maxWidth: 380, minWidth: 260),
          padding: const EdgeInsets.fromLTRB(14, 12, 6, 12),
          decoration: BoxDecoration(
            color: c.surface,
            borderRadius: BorderRadius.circular(AppRadius.md),
            border: Border.all(color: c.border),
            boxShadow: [BoxShadow(color: Colors.black.withValues(alpha: context.isDark ? 0.45 : 0.10), blurRadius: 24, offset: const Offset(0, 8))],
          ),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(padding: const EdgeInsets.only(top: 1), child: Icon(icon, color: color, size: 20)),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    if (widget.data.title != null)
                      Text(widget.data.title!, style: TextStyle(color: c.textPrimary, fontWeight: FontWeight.w600)),
                    Text(widget.data.message, style: TextStyle(color: widget.data.title == null ? c.textPrimary : c.textSecondary, height: 1.35)),
                  ],
                ),
              ),
              IconButton(
                tooltip: 'Close',
                visualDensity: VisualDensity.compact,
                iconSize: 16,
                onPressed: () => AppToast.dismiss(widget.data.id),
                icon: const Icon(Icons.close_rounded),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
