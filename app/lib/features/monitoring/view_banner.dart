import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/theme.dart';
import 'view_share_controller.dart';

/// Strip at the top of every page: a request to view me (Accept / Decline), or the red
/// "you are being viewed" bar with Stop while a view is live.
class ViewBanner extends ConsumerWidget {
  const ViewBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final share = ref.watch(viewShareProvider);
    final ctl = ref.read(viewShareProvider.notifier);
    final active = share.active;
    final children = <Widget>[
      if (active != null)
        _Bar(
          color: AppColors.danger,
          icon: active.kind == 'screen' ? Icons.screen_share_rounded : Icons.videocam_rounded,
          text:
              'You are being viewed: ${active.viewerName ?? 'a manager'} can see your ${active.what} now'
              '${share.connection == 'connected' || share.connection == null ? '' : ' (${_connection(share.connection!)})'}.',
          actions: [_BarButton(label: 'Stop', filled: true, onPressed: ctl.stop)],
        ),
      if (active == null)
        for (final r in share.requests)
          _Bar(
            color: AppColors.warning,
            icon: r.kind == 'screen' ? Icons.screen_share_outlined : Icons.videocam_outlined,
            text:
                '${r.viewerName ?? 'A manager'} asks to view your ${r.what} live. Nothing is recorded. '
                '${r.kind == 'screen' ? 'Your browser will ask which screen or window to share.' : 'Your browser will ask for the camera.'}',
            actions: [
              _BarButton(label: 'Decline', onPressed: () => ctl.decline(r)),
              _BarButton(label: share.busy ? 'Starting…' : 'Accept', filled: true, onPressed: share.busy ? null : () => ctl.accept(r)),
            ],
          ),
      if (share.error != null)
        _Bar(
          color: AppColors.info,
          icon: Icons.info_outline_rounded,
          text: share.error!,
          actions: [_BarButton(label: 'OK', onPressed: ctl.clearError)],
        ),
    ];
    if (children.isEmpty) return const SizedBox.shrink();
    return Column(mainAxisSize: MainAxisSize.min, children: children);
  }

  static String _connection(String s) => switch (s) {
    'new' || 'connecting' => 'connecting',
    'disconnected' => 'connection lost, retrying',
    'failed' => 'connection failed',
    _ => s,
  };
}

class _Bar extends StatelessWidget {
  const _Bar({required this.color, required this.icon, required this.text, required this.actions});

  final Color color;
  final IconData icon;
  final String text;
  final List<Widget> actions;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: color,
      child: SizedBox(
        width: double.infinity,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          child: Wrap(
            crossAxisAlignment: WrapCrossAlignment.center,
            alignment: WrapAlignment.spaceBetween,
            spacing: 12,
            runSpacing: 6,
            children: [
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(icon, color: Colors.white, size: 20),
                  const SizedBox(width: 10),
                  ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 760),
                    child: Text(
                      text,
                      style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w600),
                    ),
                  ),
                ],
              ),
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [for (final a in actions) Padding(padding: const EdgeInsets.only(left: 8), child: a)],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _BarButton extends StatelessWidget {
  const _BarButton({required this.label, required this.onPressed, this.filled = false});

  final String label;
  final VoidCallback? onPressed;
  final bool filled;

  @override
  Widget build(BuildContext context) {
    final style = ButtonStyle(
      visualDensity: VisualDensity.compact,
      foregroundColor: WidgetStatePropertyAll(filled ? Colors.black87 : Colors.white),
      backgroundColor: WidgetStatePropertyAll(filled ? Colors.white : Colors.transparent),
      side: const WidgetStatePropertyAll(BorderSide(color: Colors.white)),
    );
    return OutlinedButton(style: style, onPressed: onPressed, child: Text(label));
  }
}
