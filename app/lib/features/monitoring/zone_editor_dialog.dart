import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/gestures.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../employees/employees_api.dart';
import 'live_api.dart';
import 'video_view.dart';
import 'zone_geometry.dart';

(String, Color) zoneType(String t) => switch (t) {
      'work_seat' => ('Seat', AppColors.primary),
      'entry_exit' => ('Entry / exit', AppColors.accent),
      'restricted' => ('Restricted', AppColors.danger),
      _ => (t, AppColors.info),
    };

/// Draw and edit the zones of one camera (CAMR-02) and give each seat its employee (CAMR-08).
class ZoneEditorDialog extends ConsumerStatefulWidget {
  const ZoneEditorDialog({super.key, required this.cameraId, required this.canEdit});

  final String cameraId;
  final bool canEdit;

  @override
  ConsumerState<ZoneEditorDialog> createState() => _ZoneEditorDialogState();
}

class _ZoneEditorDialogState extends ConsumerState<ZoneEditorDialog> {
  CameraInfo? _camera;
  String? _error;
  String? _selected;
  List<Pt>? _drawing; // corners of a new zone while drawing
  List<Pt>? _moved; // the selected zone's corners after dragging
  int? _dragIndex;
  LiveView? _picture;
  Uint8List? _still; // a picture the office AI program took of an IP camera
  bool _asking = false;
  bool _busy = false;

  LiveApi get _api => ref.read(liveApiProvider);

  CameraZone? get _zone => _camera?.zones.where((z) => z.id == _selected).firstOrNull;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    final p = _picture;
    if (p != null) unawaited(_api.endCameraView(widget.cameraId, p.viewId).catchError((_) {}));
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final cam = await _api.camera(widget.cameraId);
      if (cam.sourceType == 'rtsp' && _still == null) _still = await _api.snapshot(widget.cameraId).catchError((_) => null);
      if (mounted) {
        setState(() {
          _camera = cam;
          _moved = null;
          if (_zone == null) _selected = null;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = friendlyError(e));
    }
  }

  /// IP cameras are read by the AI program inside the office, so the server cannot fetch a picture itself: ask for one and wait for it.
  Future<void> _askForPicture() async {
    setState(() => _asking = true);
    try {
      await _api.requestSnapshot(widget.cameraId);
      for (var i = 0; i < 18 && mounted; i++) {
        await Future<void>.delayed(const Duration(seconds: 5));
        final fresh = await _api.snapshot(widget.cameraId);
        if (fresh != null && (_still == null || fresh.length != _still!.length)) {
          if (mounted) setState(() => _still = fresh);
          if (mounted) showMessage(context, 'Picture received. Now draw the areas on it.');
          return;
        }
      }
      if (mounted) {
        showMessage(context, 'No picture came. Is the AI program running in the office? Start it, or run: python -m dempo_ai.check', error: true);
      }
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    } finally {
      if (mounted) setState(() => _asking = false);
    }
  }

  Future<void> _showPicture() async {
    try {
      final v = await _api.startCameraView(widget.cameraId);
      if (!mounted) return;
      setState(() => _picture = v);
      if (v.mode == 'unavailable') showMessage(context, v.message ?? 'No picture for this camera.', error: true);
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    }
  }

  Future<void> _run(Future<void> Function() action, String done) async {
    setState(() => _busy = true);
    try {
      await action();
      if (mounted) showMessage(context, done);
      await _load();
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _finishDrawing() async {
    final points = _drawing!;
    final details = await showDialog<_ZoneDetails>(
      context: context,
      builder: (_) => _ZoneForm(branchId: _camera!.branchId, suggestedName: 'Seat ${(_camera!.zones.length + 1)}'),
    );
    if (details == null) return;
    await _run(() async {
      await _api.createZone(widget.cameraId, {...details.toJson(), 'polygon': toApi(points)});
      if (mounted) setState(() => _drawing = null);
    }, 'Area "${details.name}" added.');
  }

  Future<void> _editDetails(CameraZone zone) async {
    final details = await showDialog<_ZoneDetails>(context: context, builder: (_) => _ZoneForm(branchId: _camera!.branchId, zone: zone));
    if (details == null) return;
    await _run(() async {
      final newEmployee = details.type == 'work_seat' ? details.employee?.id : null;
      final oldEmployee = zone.employee?.id;
      // The server wants a seat emptied before it gets a new person.
      if (oldEmployee != null && newEmployee != oldEmployee) await _api.updateZone(zone.id, {'employee_id': null});
      await _api.updateZone(zone.id, {'name': details.name, 'zone_type': details.type, 'employee_id': newEmployee});
    }, 'Area saved.');
  }

  Future<void> _delete(CameraZone zone) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Delete area?'),
        content: Text('"${zone.name}" will be removed from this camera.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Delete')),
        ],
      ),
    );
    if (ok == true) await _run(() => _api.deleteZone(zone.id), 'Area deleted.');
  }

  // ---------------------------------------------------------------- canvas gestures

  Pt _frac(Offset o, Size s) => clampPoint((o.dx / s.width, o.dy / s.height));

  void _tap(Offset o, Size s) {
    final p = _frac(o, s);
    if (_drawing != null) {
      setState(() => _drawing = [..._drawing!, p]);
      return;
    }
    final hit = _camera!.zones.reversed.where((z) => insidePolygon(p, z.points)).firstOrNull;
    setState(() {
      _selected = hit?.id;
      _moved = null;
    });
  }

  void _panStart(Offset o, Size s) {
    final zone = _zone;
    if (!widget.canEdit || zone == null || _drawing != null) return;
    _dragIndex = nearestCorner(_frac(o, s), _moved ?? zone.points, radius: 16, scaleX: s.width, scaleY: s.height);
    if (_dragIndex != null) setState(() => _moved ??= [...zone.points]);
  }

  void _panUpdate(Offset o, Size s) {
    final i = _dragIndex;
    if (i == null || _moved == null) return;
    setState(() => _moved![i] = _frac(o, s));
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final cam = _camera;
    return Dialog(
      insetPadding: const EdgeInsets.all(24),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 1180, maxHeight: 820),
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: cam == null
              ? (_error != null ? SizedBox(height: 260, child: ErrorView(message: _error!, onRetry: _load)) : const SizedBox(height: 200, child: Center(child: CircularProgressIndicator())))
              : Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(child: Text('Areas: ${cam.name}', style: context.text.titleLarge?.copyWith(fontWeight: FontWeight.w600))),
                        if (widget.canEdit && cam.sourceType == 'rtsp')
                          TextButton.icon(
                            onPressed: _asking ? null : _askForPicture,
                            icon: _asking
                                ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                                : const Icon(Icons.photo_camera_outlined, size: 18),
                            label: Text(_asking ? 'Waiting for the AI program...' : (_still == null ? 'Get picture from camera' : 'Take a new picture')),
                          )
                        else if (_picture == null)
                          TextButton.icon(
                            onPressed: _showPicture,
                            icon: const Icon(Icons.image_outlined, size: 18),
                            label: const Text('Show camera picture'),
                          ),
                        IconButton(tooltip: 'Close', onPressed: () => Navigator.pop(context), icon: const Icon(Icons.close_rounded)),
                      ],
                    ),
                    Text(
                      _drawing != null
                          ? 'Click the corners of the new zone on the picture (${_drawing!.length} so far, at least 3).'
                          : widget.canEdit
                              ? 'Click a area to select it. Drag its corners to change the shape. A person counts for a seat when the middle of their body is inside it.'
                              : 'The areas of this camera. Only the Super Admin can change them.',
                      style: TextStyle(color: c.textSecondary),
                    ),
                    const SizedBox(height: 12),
                    Expanded(
                      child: LayoutBuilder(
                        builder: (context, box) {
                          final wide = box.maxWidth > 820;
                          final canvas = _canvas(cam);
                          final side = _sidePanel(cam);
                          return wide
                              ? Row(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [Expanded(child: canvas), const SizedBox(width: 16), SizedBox(width: 300, child: side)],
                                )
                              : ListView(children: [canvas, const SizedBox(height: 12), SizedBox(height: 360, child: side)]);
                        },
                      ),
                    ),
                  ],
                ),
        ),
      ),
    );
  }

  Widget _canvas(CameraInfo cam) {
    final picture = _picture;
    return AspectRatio(
      aspectRatio: 16 / 9,
      child: ClipRRect(
        borderRadius: BorderRadius.circular(AppRadius.md),
        child: LayoutBuilder(
          builder: (context, box) {
            final size = Size(box.maxWidth, box.maxHeight);
            return Stack(
              fit: StackFit.expand,
              children: [
                const ColoredBox(color: Color(0xFF1B2230)),
                if (_still != null && picture?.playbackUrl == null) IgnorePointer(child: Image.memory(_still!, fit: BoxFit.fill, gaplessPlayback: true)),
                if (picture?.playbackUrl != null) IgnorePointer(child: VideoView(src: picture!.playbackUrl, fit: 'fill')),
                GestureDetector(
                  behavior: HitTestBehavior.opaque,
                  dragStartBehavior: DragStartBehavior.down,
                  onTapUp: (d) => _tap(d.localPosition, size),
                  onPanStart: (d) => _panStart(d.localPosition, size),
                  onPanUpdate: (d) => _panUpdate(d.localPosition, size),
                  onPanEnd: (_) => _dragIndex = null,
                  child: CustomPaint(
                    painter: _ZonePainter(
                      zones: cam.zones,
                      selected: _selected,
                      moved: _moved,
                      drawing: _drawing,
                      grid: picture?.playbackUrl == null && _still == null,
                    ),
                  ),
                ),
              ],
            );
          },
        ),
      ),
    );
  }

  Widget _sidePanel(CameraInfo cam) {
    final c = context.colors;
    final zone = _zone;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (widget.canEdit)
          if (_drawing == null)
            FilledButton.icon(
              onPressed: _busy ? null : () => setState(() {
                _drawing = [];
                _selected = null;
                _moved = null;
              }),
              icon: const Icon(Icons.add),
              label: const Text('Draw a new area'),
            )
          else
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                FilledButton(onPressed: _drawing!.length >= 3 && !_busy ? _finishDrawing : null, child: const Text('Finish')),
                OutlinedButton(
                  onPressed: _drawing!.isEmpty ? null : () => setState(() => _drawing = _drawing!.sublist(0, _drawing!.length - 1)),
                  child: const Text('Undo corner'),
                ),
                TextButton(onPressed: () => setState(() => _drawing = null), child: const Text('Cancel')),
              ],
            ),
        if (_moved != null && zone != null) ...[
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: FilledButton(
                  onPressed: _busy ? null : () => _run(() => _api.updateZone(zone.id, {'polygon': toApi(_moved!)}), 'Shape saved.'),
                  child: const Text('Save shape'),
                ),
              ),
              const SizedBox(width: 8),
              TextButton(onPressed: () => setState(() => _moved = null), child: const Text('Undo')),
            ],
          ),
        ],
        const SizedBox(height: 12),
        Expanded(
          child: cam.zones.isEmpty
              ? Center(child: Text('No areas yet.', style: TextStyle(color: c.textSecondary)))
              : ListView(
                  children: [
                    for (final z in cam.zones)
                      Card(
                        color: z.id == _selected ? AppColors.primary.withValues(alpha: 0.12) : null,
                        child: ListTile(
                          dense: true,
                          onTap: () => setState(() {
                            _selected = z.id;
                            _moved = null;
                          }),
                          leading: Icon(Icons.crop_square_rounded, color: zoneType(z.type).$2),
                          title: Text(z.name),
                          subtitle: Text(z.type == 'work_seat' ? (z.employee?.fullName ?? 'No employee yet') : zoneType(z.type).$1),
                          trailing: widget.canEdit
                              ? PopupMenuButton<String>(
                                  onSelected: (v) => v == 'edit' ? _editDetails(z) : _delete(z),
                                  itemBuilder: (_) => const [
                                    PopupMenuItem(value: 'edit', child: Text('Name, type and employee')),
                                    PopupMenuItem(value: 'delete', child: Text('Delete')),
                                  ],
                                )
                              : null,
                        ),
                      ),
                  ],
                ),
        ),
      ],
    );
  }
}

class _ZonePainter extends CustomPainter {
  _ZonePainter({required this.zones, required this.selected, required this.moved, required this.drawing, required this.grid});

  final List<CameraZone> zones;
  final String? selected;
  final List<Pt>? moved;
  final List<Pt>? drawing;
  final bool grid;

  Offset _o(Pt p, Size s) => Offset(p.$1 * s.width, p.$2 * s.height);

  @override
  void paint(Canvas canvas, Size size) {
    if (grid) {
      final line = Paint()..color = Colors.white.withValues(alpha: 0.07);
      for (var i = 1; i < 10; i++) {
        canvas.drawLine(Offset(size.width * i / 10, 0), Offset(size.width * i / 10, size.height), line);
        canvas.drawLine(Offset(0, size.height * i / 10), Offset(size.width, size.height * i / 10), line);
      }
    }
    for (final z in zones) {
      final isSel = z.id == selected;
      final pts = isSel && moved != null ? moved! : z.points;
      final color = zoneType(z.type).$2;
      final path = Path()..addPolygon([for (final p in pts) _o(p, size)], true);
      canvas.drawPath(path, Paint()..color = color.withValues(alpha: isSel ? 0.32 : 0.18));
      canvas.drawPath(path, Paint()..style = PaintingStyle.stroke..strokeWidth = isSel ? 3 : 2..color = color);
      if (isSel) {
        for (final p in pts) {
          canvas.drawCircle(_o(p, size), 7, Paint()..color = Colors.white);
          canvas.drawCircle(_o(p, size), 7, Paint()..style = PaintingStyle.stroke..strokeWidth = 2..color = color);
        }
      }
      final label = z.type == 'work_seat' && z.employee != null ? '${z.name} · ${z.employee!.fullName}' : z.name;
      final tp = TextPainter(
        text: TextSpan(text: label, style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w600)),
        textDirection: TextDirection.ltr,
      )..layout(maxWidth: 220);
      final top = pts.reduce((a, b) => a.$2 <= b.$2 ? a : b);
      var at = _o(top, size).translate(0, -tp.height - 4);
      if (at.dy < 2) at = _o(top, size).translate(4, 4); // no room above: put the label inside the zone
      canvas.drawRRect(
        RRect.fromRectAndRadius(Rect.fromLTWH(at.dx - 4, at.dy - 2, tp.width + 8, tp.height + 4), const Radius.circular(4)),
        Paint()..color = color.withValues(alpha: 0.85),
      );
      tp.paint(canvas, at);
    }
    final d = drawing;
    if (d != null && d.isNotEmpty) {
      final paint = Paint()..style = PaintingStyle.stroke..strokeWidth = 2..color = AppColors.warning;
      final path = Path()..addPolygon([for (final p in d) _o(p, size)], d.length >= 3);
      canvas.drawPath(path, paint);
      for (final p in d) {
        canvas.drawCircle(_o(p, size), 5, Paint()..color = AppColors.warning);
      }
    }
  }

  @override
  bool shouldRepaint(covariant _ZonePainter old) => true;
}

class _ZoneDetails {
  _ZoneDetails(this.name, this.type, this.employee);

  final String name;
  final String type;
  final ZoneEmployee? employee;

  Map<String, dynamic> toJson() => {'name': name, 'zone_type': type, if (type == 'work_seat' && employee != null) 'employee_id': employee!.id};
}

/// Name, type and (for a seat) the employee who sits there.
class _ZoneForm extends ConsumerStatefulWidget {
  const _ZoneForm({required this.branchId, this.zone, this.suggestedName});

  final String branchId;
  final CameraZone? zone;
  final String? suggestedName;

  @override
  ConsumerState<_ZoneForm> createState() => _ZoneFormState();
}

class _ZoneFormState extends ConsumerState<_ZoneForm> {
  late final _name = TextEditingController(text: widget.zone?.name ?? widget.suggestedName);
  late String _type = widget.zone?.type ?? 'work_seat';
  late ZoneEmployee? _employee = widget.zone?.employee;
  bool _cleared = false;

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  Future<Iterable<Employee>> _search(String text) async {
    try {
      final page = await ref
          .read(employeesApiProvider)
          .list(EmployeeQuery(search: text.trim().isEmpty ? null : text.trim(), branchId: widget.branchId, status: 'active', pageSize: 25));
      return page.items;
    } catch (_) {
      return const [];
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(widget.zone == null ? 'New area' : 'Edit area'),
      content: SizedBox(
        width: 420,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            TextField(controller: _name, decoration: const InputDecoration(labelText: 'Name')),
            const SizedBox(height: 12),
            DropdownButtonFormField<String>(
              initialValue: _type,
              decoration: const InputDecoration(labelText: 'Type'),
              items: const [
                DropdownMenuItem(value: 'work_seat', child: Text('Seat (one employee)')),
                DropdownMenuItem(value: 'entry_exit', child: Text('Entry / exit (door count)')),
                DropdownMenuItem(value: 'restricted', child: Text('Restricted area')),
              ],
              onChanged: (v) => setState(() => _type = v!),
            ),
            if (_type == 'work_seat') ...[
              const SizedBox(height: 12),
              if (_employee != null && !_cleared)
                InputDecorator(
                  decoration: const InputDecoration(labelText: 'Employee at this seat'),
                  child: Row(
                    children: [
                      Expanded(child: Text('${_employee!.fullName} (${_employee!.code})')),
                      TextButton(onPressed: () => setState(() => _cleared = true), child: const Text('Change')),
                    ],
                  ),
                )
              else
                Autocomplete<Employee>(
                  optionsBuilder: (v) => _search(v.text),
                  displayStringForOption: (e) => '${e.fullName} (${e.code})',
                  onSelected: (e) => setState(() {
                    _employee = ZoneEmployee(id: e.id, code: e.code, fullName: e.fullName);
                    _cleared = false;
                  }),
                  fieldViewBuilder: (context, controller, focus, submit) => TextField(
                    controller: controller,
                    focusNode: focus,
                    decoration: const InputDecoration(
                      labelText: 'Employee at this seat',
                      hintText: 'Type a name; leave empty for no one',
                      prefixIcon: Icon(Icons.person_search_outlined),
                    ),
                  ),
                ),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
        FilledButton(
          onPressed: () {
            final name = _name.text.trim();
            if (name.length < 2) return;
            Navigator.pop(context, _ZoneDetails(name, _type, _cleared ? null : _employee));
          },
          child: const Text('Save'),
        ),
      ],
    );
  }
}
