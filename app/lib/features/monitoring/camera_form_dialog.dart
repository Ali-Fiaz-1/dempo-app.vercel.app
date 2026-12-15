import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/theme.dart';
import 'live_api.dart';

/// Add or edit a camera (CAMR-01, CAMR-04, CAMR-05). Super Admin only.
class CameraFormDialog extends ConsumerStatefulWidget {
  const CameraFormDialog({super.key, this.camera, required this.branches});

  final CameraInfo? camera;
  final List<Branch> branches;

  @override
  ConsumerState<CameraFormDialog> createState() => _CameraFormDialogState();
}

class _CameraFormDialogState extends ConsumerState<CameraFormDialog> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.camera?.name);
  final _url = TextEditingController();
  late final _file = TextEditingController(text: widget.camera?.simulatedSource);
  late String _type = widget.camera?.sourceType ?? 'rtsp';
  late String? _branchId = widget.camera?.branchId ?? (widget.branches.length == 1 ? widget.branches.first.id : null);
  late int _interval = widget.camera?.frameInterval ?? 1;
  late bool _active = widget.camera?.isActive ?? true;
  bool _saving = false;
  String? _error;

  bool get _editing => widget.camera != null;

  @override
  void dispose() {
    _name.dispose();
    _url.dispose();
    _file.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    final url = _url.text.trim();
    final file = _file.text.trim();
    final api = ref.read(liveApiProvider);
    try {
      final CameraInfo saved;
      if (_editing) {
        saved = await api.updateCamera(widget.camera!.id, {
          'name': _name.text.trim(),
          'frame_interval_seconds': _interval,
          'is_active': _active,
          if (_type == 'rtsp' && url.isNotEmpty) 'stream_url': url,
          if (_type == 'simulated') 'simulated_source': file,
        });
      } else {
        saved = await api.createCamera({
          'branch_id': _branchId,
          'name': _name.text.trim(),
          'source_type': _type,
          'frame_interval_seconds': _interval,
          if (_type == 'rtsp') 'stream_url': url,
          if (_type == 'simulated') 'simulated_source': file,
        });
      }
      if (mounted) Navigator.of(context).pop(saved);
    } catch (e) {
      if (mounted) setState(() => _error = friendlyError(e));
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return AlertDialog(
      title: Text(_editing ? 'Edit camera' : 'Add camera'),
      content: SizedBox(
        width: 460,
        child: Form(
          key: _form,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (!_editing) ...[
                  DropdownButtonFormField<String>(
                    initialValue: _branchId,
                    decoration: const InputDecoration(labelText: 'Branch'),
                    items: [for (final b in widget.branches) DropdownMenuItem(value: b.id, child: Text(b.name))],
                    validator: (v) => v == null ? 'Choose a branch' : null,
                    onChanged: (v) => setState(() => _branchId = v),
                  ),
                  const SizedBox(height: 12),
                  SegmentedButton<String>(
                    segments: const [
                      ButtonSegment(value: 'rtsp', label: Text('IP camera'), icon: Icon(Icons.videocam_outlined)),
                      ButtonSegment(value: 'simulated', label: Text('Simulated'), icon: Icon(Icons.movie_outlined)),
                    ],
                    selected: {_type},
                    onSelectionChanged: (s) => setState(() => _type = s.first),
                  ),
                  const SizedBox(height: 12),
                ],
                TextFormField(
                  controller: _name,
                  decoration: const InputDecoration(labelText: 'Name', hintText: 'e.g. Lahore office floor'),
                  validator: (v) => (v ?? '').trim().length < 2 ? 'At least 2 letters' : null,
                ),
                const SizedBox(height: 12),
                if (_type == 'rtsp')
                  TextFormField(
                    controller: _url,
                    decoration: InputDecoration(
                      labelText: 'Stream address',
                      hintText: 'rtsp://user:password@192.168.1.20/stream1',
                      helperText: _editing ? 'Now: ${widget.camera!.streamUrl ?? '—'}. Leave empty to keep it.' : 'The password is stored encrypted.',
                      helperMaxLines: 2,
                    ),
                    validator: (v) {
                      final t = (v ?? '').trim();
                      if (t.isEmpty) return _editing ? null : 'Enter the stream address';
                      return t.toLowerCase().startsWith('rtsp://') || t.toLowerCase().startsWith('rtsps://') ? null : 'Must start with rtsp://';
                    },
                  )
                else
                  TextFormField(
                    controller: _file,
                    decoration: const InputDecoration(
                      labelText: 'Video file',
                      hintText: 'office.mp4',
                      helperText: 'A file in the AI service\'s samples folder, played in a loop.',
                    ),
                    validator: (v) => RegExp(r'^[\w][\w .\-]{0,200}\.(mp4|avi|mov|mkv)$', caseSensitive: false).hasMatch((v ?? '').trim())
                        ? null
                        : 'A file name such as office.mp4 (no folders)',
                  ),
                const SizedBox(height: 16),
                Text('Analyse one frame every $_interval s', style: TextStyle(color: c.textSecondary)),
                Slider(
                  value: _interval.toDouble(),
                  min: 1,
                  max: 10,
                  divisions: 9,
                  label: '$_interval s',
                  onChanged: (v) => setState(() => _interval = v.round()),
                ),
                if (_editing)
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Camera on'),
                    subtitle: const Text('Switched-off cameras are not analysed and cannot be viewed.'),
                    value: _active,
                    onChanged: (v) => setState(() => _active = v),
                  ),
                if (_error != null)
                  Padding(padding: const EdgeInsets.only(top: 8), child: Text(_error!, style: const TextStyle(color: AppColors.danger))),
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(onPressed: _saving ? null : () => Navigator.pop(context), child: const Text('Cancel')),
        FilledButton(onPressed: _saving ? null : _save, child: Text(_saving ? 'Saving…' : 'Save')),
      ],
    );
  }
}
