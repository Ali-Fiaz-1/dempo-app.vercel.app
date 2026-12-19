import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/permissions.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import '../branches/branches_api.dart';
import 'camera_form_dialog.dart';
import 'camera_view_dialog.dart';
import 'live_api.dart';
import 'zone_editor_dialog.dart';

(String, Color) cameraStatus(String s) => switch (s) {
      'online' => ('Online', AppColors.accent),
      'degraded' => ('Degraded', AppColors.warning),
      _ => ('Offline', AppColors.danger),
    };

String cameraSource(CameraInfo c) => switch (c.sourceType) {
      'rtsp' => 'IP camera',
      'simulated' => 'Test video · ${c.simulatedSource ?? ''}',
      'webcam' => 'Browser webcams (made by the system)',
      _ => c.sourceType,
    };

/// Cameras, their health, seat zones and live view (CAMR-01 to CAMR-08).
class CamerasScreen extends ConsumerStatefulWidget {
  const CamerasScreen({super.key});

  @override
  ConsumerState<CamerasScreen> createState() => _CamerasScreenState();
}

class _CamerasScreenState extends ConsumerState<CamerasScreen> {
  List<CameraInfo>? _cameras;
  Map<String, String> _branchNames = const {};
  List<Branch> _branches = const [];
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final cams = await ref.read(liveApiProvider).cameras();
      var branches = _branches;
      if (branches.isEmpty && ref.read(currentUserProvider).canAny(Perm.anyBranches)) {
        try {
          branches = await ref.read(branchesApiProvider).list();
        } catch (_) {}
      }
      if (mounted) {
        setState(() {
          _cameras = cams;
          _branches = branches;
          _branchNames = {for (final b in branches) b.id: b.name};
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = friendlyError(e));
    }
  }

  Future<void> _form([CameraInfo? camera]) async {
    final saved = await showDialog<CameraInfo>(
      context: context,
      builder: (_) => CameraFormDialog(camera: camera, branches: _branches.where((b) => b.isActive).toList()),
    );
    if (saved != null && mounted) {
      showMessage(context, camera == null ? 'Camera "${saved.name}" added.' : 'Camera saved.');
      _load();
    }
  }

  Future<void> _test(CameraInfo camera) async {
    try {
      final message = await ref.read(liveApiProvider).testCamera(camera.id);
      if (mounted) showMessage(context, message);
      _load();
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    }
  }

  Future<void> _delete(CameraInfo camera) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Delete camera?'),
        content: Text('"${camera.name}" and its ${camera.zoneCount} zones will be deleted. Results already stored are kept.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: AppColors.danger),
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (ok != true) return;
    try {
      await ref.read(liveApiProvider).deleteCamera(camera.id);
      if (mounted) showMessage(context, 'Camera deleted.');
      _load();
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    }
  }

  Future<void> _zones(CameraInfo camera) async {
    await showDialog<void>(context: context, builder: (_) => ZoneEditorDialog(cameraId: camera.id, canEdit: _canManage));
    _load();
  }

  bool get _canManage => ref.read(currentUserProvider).can(Perm.camerasManage);

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(currentUserProvider);
    final cams = _cameras;
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        PageHeader(
          title: 'Cameras',
          subtitle: 'Office cameras, seat zones, health and live view',
          actions: [
            OutlinedButton.icon(onPressed: _load, icon: const Icon(Icons.refresh_rounded, size: 18), label: const Text('Refresh')),
            if (me.can(Perm.camerasManage))
              FilledButton.icon(onPressed: () => _form(), icon: const Icon(Icons.add), label: const Text('Add camera')),
          ],
        ),
        const SizedBox(height: 20),
        if (_error != null)
          ErrorView(message: _error!, onRetry: _load)
        else if (cams == null)
          const SkeletonCards(count: 3, height: 150)
        else if (cams.isEmpty)
          EmptyState(
            title: 'No cameras yet',
            message: me.can(Perm.camerasManage)
                ? 'Add an IP camera (rtsp://…) or a simulated camera that plays a demo video.'
                : 'The Super Admin adds the cameras.',
            icon: Icons.videocam_off_outlined,
          )
        else
          Wrap(
            spacing: 16,
            runSpacing: 16,
            children: [
              for (final cam in cams)
                SizedBox(
                  width: 380,
                  child: _CameraCard(
                    camera: cam,
                    branch: _branchNames[cam.branchId],
                    canManage: me.can(Perm.camerasManage),
                    canWatch: me.can(Perm.monitoringView),
                    onZones: () => _zones(cam),
                    onWatch: () => showCameraViewDialog(context, cam),
                    onEdit: () => _form(cam),
                    onTest: () => _test(cam),
                    onDelete: () => _delete(cam),
                  ),
                ),
            ],
          ),
      ],
    );
  }
}

class _CameraCard extends StatelessWidget {
  const _CameraCard({
    required this.camera,
    required this.branch,
    required this.canManage,
    required this.canWatch,
    required this.onZones,
    required this.onWatch,
    required this.onEdit,
    required this.onTest,
    required this.onDelete,
  });

  final CameraInfo camera;
  final String? branch;
  final bool canManage;
  final bool canWatch;
  final VoidCallback onZones;
  final VoidCallback onWatch;
  final VoidCallback onEdit;
  final VoidCallback onTest;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final (label, color) = camera.isWebcam ? ('Always on', AppColors.info) : cameraStatus(camera.status);
    final seen = camera.lastSeenAt == null ? 'never' : DateFormat('d MMM, h:mm a').format(camera.lastSeenAt!);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(camera.isWebcam ? Icons.laptop_chromebook_outlined : Icons.videocam_outlined, color: AppColors.primary),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(camera.name, style: context.text.titleMedium?.copyWith(fontWeight: FontWeight.w600), overflow: TextOverflow.ellipsis),
                ),
                AppBadge(camera.isActive ? label : 'Switched off', color: camera.isActive ? color : const Color(0xFF8A97AB)),
              ],
            ),
            const SizedBox(height: 8),
            Text([?branch, cameraSource(camera)].join(' · '), style: TextStyle(color: c.textSecondary)),
            if (!camera.isWebcam) ...[
              const SizedBox(height: 4),
              Text(
                'Last frames: $seen${camera.lastFps == null ? '' : ' · ${camera.lastFps!.toStringAsFixed(1)} fps'}'
                ' · every ${camera.frameInterval} s · ${camera.zoneCount} zones',
                style: TextStyle(color: c.textMuted, fontSize: 12),
              ),
            ],
            if (camera.lastTestMessage != null) ...[
              const SizedBox(height: 4),
              Text('Last test: ${camera.lastTestMessage}', style: TextStyle(color: c.textMuted, fontSize: 12)),
            ],
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                if (!camera.isWebcam) ...[
                  OutlinedButton.icon(onPressed: onZones, icon: const Icon(Icons.crop_free_rounded, size: 18), label: const Text('Zones')),
                  if (canWatch && camera.isActive)
                    OutlinedButton.icon(onPressed: onWatch, icon: const Icon(Icons.play_circle_outline_rounded, size: 18), label: const Text('Live view')),
                ],
                if (canManage && !camera.isWebcam)
                  PopupMenuButton<String>(
                    tooltip: 'More',
                    onSelected: (v) => switch (v) {
                      'edit' => onEdit(),
                      'test' => onTest(),
                      _ => onDelete(),
                    },
                    itemBuilder: (_) => const [
                      PopupMenuItem(value: 'edit', child: Text('Edit')),
                      PopupMenuItem(value: 'test', child: Text('Connection test')),
                      PopupMenuItem(value: 'delete', child: Text('Delete')),
                    ],
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
