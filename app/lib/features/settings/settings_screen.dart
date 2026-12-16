import 'dart:convert';
import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'profiles_tab.dart';
import 'settings_api.dart';

/// Settings centre (Part 2.6): setup checklist, company profile, branding, score weights (D5), AI threshold profiles
/// (POST-04, Part 3.5) and data & privacy (NFR-05, AUTH-11).
class SettingsScreen extends ConsumerStatefulWidget {
  const SettingsScreen({super.key});

  @override
  ConsumerState<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends ConsumerState<SettingsScreen> {
  CompanySettings? _settings;
  SetupStatus? _setup;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final api = ref.read(settingsApiProvider);
      final results = await Future.wait([api.get(), api.setup()]);
      if (!mounted) return;
      setState(() {
        _settings = results[0] as CompanySettings;
        _setup = results[1] as SetupStatus;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _save(Map<String, dynamic> body, String done) async {
    try {
      final s = await ref.read(settingsApiProvider).update(body);
      if (mounted) {
        setState(() => _settings = s);
        AppToast.show(context, done, kind: ToastKind.success);
      }
    } on ApiException catch (e) {
      if (mounted) AppToast.show(context, e.message, kind: ToastKind.error);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = _settings;
    return DefaultTabController(
      length: 6,
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const PageHeader(title: 'Settings', subtitle: 'Your company, branding, scoring and privacy'),
            const SizedBox(height: 12),
            const TabBar(
              isScrollable: true,
              tabAlignment: TabAlignment.start,
              tabs: [Tab(text: 'Setup'), Tab(text: 'Company'), Tab(text: 'Branding'), Tab(text: 'Score weights'), Tab(text: 'AI profiles'), Tab(text: 'Data & privacy')],
            ),
            const SizedBox(height: 16),
            Expanded(
              child: _error != null
                  ? ErrorView(message: _error!, onRetry: _load)
                  : s == null
                      ? const SkeletonList()
                      : TabBarView(
                          children: [
                            _SetupTab(setup: _setup!, onChanged: _load),
                            _CompanyTab(settings: s, onSave: _save),
                            _BrandingTab(settings: s, onSave: _save),
                            _WeightsTab(settings: s, onSave: _save),
                            const ProfilesTab(),
                            _PrivacyTab(settings: s, onSave: _save),
                          ],
                        ),
            ),
          ],
        ),
      ),
    );
  }
}

typedef _Save = Future<void> Function(Map<String, dynamic> body, String done);

class _SetupTab extends ConsumerWidget {
  const _SetupTab({required this.setup, required this.onChanged});

  final SetupStatus setup;
  final VoidCallback onChanged;

  static const _links = {
    'company': ('/settings', 'Fill in the Company tab'),
    'branches': ('/branches', 'Add branches'),
    'departments': ('/branches', 'Add departments in a branch'),
    'shifts': ('/shifts', 'Add shifts'),
    'holidays': ('/shifts', 'Add holidays'),
    'employees': ('/employees', 'Add or import employees'),
  };

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final done = setup.steps.where((s) => s.done).length;
    final c = context.colors;
    return ListView(
      children: [
        SectionCard(
          title: setup.completed ? 'Setup is finished' : 'Get your company ready',
          subtitle: '$done of ${setup.steps.length} steps done',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              ClipRRect(
                borderRadius: BorderRadius.circular(8),
                child: LinearProgressIndicator(value: done / setup.steps.length, minHeight: 8),
              ),
              const SizedBox(height: 12),
              for (final step in setup.steps)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(step.done ? Icons.check_circle_rounded : Icons.radio_button_unchecked, color: step.done ? AppColors.accent : c.textMuted),
                  title: Text(step.title, style: const TextStyle(fontWeight: FontWeight.w600)),
                  subtitle: Text(step.done && step.key != 'company' ? '${step.count} added' : (_links[step.key]?.$2 ?? '')),
                  trailing: step.key == 'company' ? null : const Icon(Icons.chevron_right),
                  onTap: step.key == 'company' ? null : () => context.go(_links[step.key]!.$1),
                ),
              if (!setup.completed) ...[
                const SizedBox(height: 8),
                FilledButton(
                  onPressed: () async {
                    try {
                      await ref.read(settingsApiProvider).completeSetup();
                      if (context.mounted) AppToast.show(context, 'Setup marked as finished.', kind: ToastKind.success);
                      onChanged();
                    } on ApiException catch (e) {
                      if (context.mounted) AppToast.show(context, e.message, kind: ToastKind.error);
                    }
                  },
                  child: const Text('Mark setup as finished'),
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }
}

class _CompanyTab extends StatefulWidget {
  const _CompanyTab({required this.settings, required this.onSave});

  final CompanySettings settings;
  final _Save onSave;

  @override
  State<_CompanyTab> createState() => _CompanyTabState();
}

class _CompanyTabState extends State<_CompanyTab> {
  final _formKey = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.settings.companyName);
  late final _legal = TextEditingController(text: widget.settings.legalName);
  late final _email = TextEditingController(text: widget.settings.contactEmail);
  late final _phone = TextEditingController(text: widget.settings.phone);
  late final _website = TextEditingController(text: widget.settings.website);
  late final _address = TextEditingController(text: widget.settings.address);

  @override
  void dispose() {
    for (final c in [_name, _legal, _email, _phone, _website, _address]) {
      c.dispose();
    }
    super.dispose();
  }

  String? _v(TextEditingController c) => c.text.trim().isEmpty ? null : c.text.trim();

  @override
  Widget build(BuildContext context) {
    return ListView(
      children: [
        SectionCard(
          title: 'Company profile',
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                TextFormField(controller: _name, decoration: const InputDecoration(labelText: 'Company name'), validator: (v) => (v ?? '').trim().length < 2 ? 'Enter the company name.' : null),
                const SizedBox(height: 14),
                TextFormField(controller: _legal, decoration: const InputDecoration(labelText: 'Legal name (optional)')),
                const SizedBox(height: 14),
                TextFormField(controller: _email, keyboardType: TextInputType.emailAddress, decoration: const InputDecoration(labelText: 'Contact email')),
                const SizedBox(height: 14),
                TextFormField(controller: _phone, keyboardType: TextInputType.phone, decoration: const InputDecoration(labelText: 'Phone')),
                const SizedBox(height: 14),
                TextFormField(controller: _website, decoration: const InputDecoration(labelText: 'Website')),
                const SizedBox(height: 14),
                TextFormField(controller: _address, maxLines: 2, decoration: const InputDecoration(labelText: 'Head office address')),
                const SizedBox(height: 18),
                FilledButton(
                  onPressed: () {
                    if (!_formKey.currentState!.validate()) return;
                    widget.onSave({
                      'company_name': _name.text.trim(),
                      'legal_name': _v(_legal),
                      'contact_email': _v(_email),
                      'phone': _v(_phone),
                      'website': _v(_website),
                      'address': _v(_address),
                    }, 'Company profile saved.');
                  },
                  child: const Text('Save'),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _BrandingTab extends StatefulWidget {
  const _BrandingTab({required this.settings, required this.onSave});

  final CompanySettings settings;
  final _Save onSave;

  @override
  State<_BrandingTab> createState() => _BrandingTabState();
}

class _BrandingTabState extends State<_BrandingTab> {
  static const _palette = ['#4F7CFF', '#22C3A6', '#8B5CF6', '#F59E0B', '#EF4444', '#0EA5E9', '#EC4899', '#64748B'];
  late String _color = widget.settings.brandColor;
  late String? _logo = widget.settings.logo;

  Color _parse(String hex) => Color(int.parse('FF${hex.substring(1)}', radix: 16));

  Future<void> _pickLogo() async {
    final picked = await FilePicker.pickFiles(type: FileType.custom, allowedExtensions: ['png', 'jpg', 'jpeg', 'webp']);
    final file = picked.firstOrNull;
    if (file == null) return;
    final bytes = await file.readAsBytes();
    if (!mounted) return;
    if (bytes.length > 200 * 1024) {
      AppToast.show(context, 'The logo is larger than 200 KB. Use a smaller image.', kind: ToastKind.error);
      return;
    }
    final ext = file.name.toLowerCase().split('.').last;
    final mime = ext == 'png' ? 'png' : (ext == 'webp' ? 'webp' : 'jpeg');
    setState(() => _logo = 'data:image/$mime;base64,${base64Encode(bytes)}');
  }

  Uint8List? get _logoBytes => _logo == null ? null : base64Decode(_logo!.split(',').last);

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final bytes = _logoBytes;
    return ListView(
      children: [
        SectionCard(
          title: 'Logo',
          subtitle: 'PNG, JPG or WebP, up to 200 KB. Shown on the sign-in page.',
          child: Row(
            children: [
              Container(
                width: 88,
                height: 88,
                decoration: BoxDecoration(color: c.surfaceHigh, borderRadius: BorderRadius.circular(AppRadius.md), border: Border.all(color: c.border)),
                clipBehavior: Clip.antiAlias,
                child: bytes == null ? Icon(Icons.image_outlined, color: c.textMuted, size: 32) : Image.memory(bytes, fit: BoxFit.contain),
              ),
              const SizedBox(width: 16),
              Wrap(
                spacing: 8,
                children: [
                  OutlinedButton.icon(onPressed: _pickLogo, icon: const Icon(Icons.upload_outlined, size: 18), label: const Text('Choose logo')),
                  if (_logo != null) TextButton(onPressed: () => setState(() => _logo = null), child: const Text('Remove')),
                ],
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        SectionCard(
          title: 'Brand colour',
          child: Wrap(
            spacing: 12,
            runSpacing: 12,
            children: [
              for (final hex in _palette)
                InkWell(
                  borderRadius: BorderRadius.circular(20),
                  onTap: () => setState(() => _color = hex),
                  child: Container(
                    width: 40,
                    height: 40,
                    decoration: BoxDecoration(
                      color: _parse(hex),
                      shape: BoxShape.circle,
                      border: Border.all(color: _color == hex ? c.textPrimary : Colors.transparent, width: 3),
                    ),
                    child: _color == hex ? const Icon(Icons.check, color: Colors.white, size: 20) : null,
                  ),
                ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        Align(
          alignment: Alignment.centerLeft,
          child: FilledButton(onPressed: () => widget.onSave({'logo_data_url': _logo ?? '', 'brand_color': _color}, 'Branding saved.'), child: const Text('Save branding')),
        ),
      ],
    );
  }
}

class _WeightsTab extends StatefulWidget {
  const _WeightsTab({required this.settings, required this.onSave});

  final CompanySettings settings;
  final _Save onSave;

  @override
  State<_WeightsTab> createState() => _WeightsTabState();
}

class _WeightsTabState extends State<_WeightsTab> {
  late final Map<String, double> _w = {
    'attendance': widget.settings.wAttendance.toDouble(),
    'active': widget.settings.wActive.toDouble(),
    'posture': widget.settings.wPosture.toDouble(),
    'tasks': widget.settings.wTasks.toDouble(),
  };
  static const _labels = {
    'attendance': ('Attendance', 'Arriving on time and completing the day'),
    'active': ('Active time', 'Time at the desk, seen by the cameras'),
    'posture': ('Posture', 'Healthy sitting posture'),
    'tasks': ('Tasks', 'Tasks finished on time'),
  };

  int get _total => _w.values.fold(0, (a, b) => a + b.round());

  @override
  Widget build(BuildContext context) {
    final ok = _total == 100;
    return ListView(
      children: [
        SectionCard(
          title: 'Efficiency score weights',
          subtitle: 'How much each part counts in the 0–100 score. They must add up to 100.',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              for (final e in _labels.entries)
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Row(
                    children: [
                      SizedBox(
                        width: 200,
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(e.value.$1, style: const TextStyle(fontWeight: FontWeight.w600)),
                            Text(e.value.$2, style: TextStyle(color: context.colors.textMuted, fontSize: 12)),
                          ],
                        ),
                      ),
                      Expanded(child: Slider(value: _w[e.key]!, min: 0, max: 100, divisions: 100, onChanged: (v) => setState(() => _w[e.key] = v))),
                      SizedBox(width: 48, child: Text('${_w[e.key]!.round()}%', textAlign: TextAlign.end, style: const TextStyle(fontFeatures: tabularFigures))),
                    ],
                  ),
                ),
              Row(
                children: [
                  AppBadge('Total $_total%', color: ok ? AppColors.accent : AppColors.danger),
                  const SizedBox(width: 12),
                  if (!ok) Text('Change the sliders until the total is 100.', style: TextStyle(color: context.colors.textSecondary)),
                ],
              ),
              const SizedBox(height: 14),
              Wrap(
                spacing: 8,
                children: [
                  FilledButton(
                    onPressed: ok
                        ? () => widget.onSave({
                              'weight_attendance': _w['attendance']!.round(),
                              'weight_active': _w['active']!.round(),
                              'weight_posture': _w['posture']!.round(),
                              'weight_tasks': _w['tasks']!.round(),
                            }, 'Score weights saved.')
                        : null,
                    child: const Text('Save weights'),
                  ),
                  TextButton(
                    onPressed: () => setState(() => _w
                      ..['attendance'] = 25
                      ..['active'] = 35
                      ..['posture'] = 15
                      ..['tasks'] = 25),
                    child: const Text('Reset to default'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _PrivacyTab extends StatefulWidget {
  const _PrivacyTab({required this.settings, required this.onSave});

  final CompanySettings settings;
  final _Save onSave;

  @override
  State<_PrivacyTab> createState() => _PrivacyTabState();
}

class _PrivacyTabState extends State<_PrivacyTab> {
  late double _days = widget.settings.retentionDays.toDouble().clamp(30, 1095);
  late final _notice = TextEditingController(text: widget.settings.noticeText ?? widget.settings.defaultNotice);

  @override
  void dispose() {
    _notice.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return ListView(
      children: [
        SectionCard(
          title: 'Data retention',
          subtitle: 'Detailed per-minute results are deleted after this many days. Daily totals stay.',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(child: Slider(value: _days, min: 30, max: 1095, divisions: 71, label: '${_days.round()} days', onChanged: (v) => setState(() => _days = v))),
                  SizedBox(width: 90, child: Text('${_days.round()} days', textAlign: TextAlign.end, style: const TextStyle(fontFeatures: tabularFigures))),
                ],
              ),
              FilledButton(onPressed: () => widget.onSave({'data_retention_days': _days.round()}, 'Retention saved.'), child: const Text('Save retention')),
            ],
          ),
        ),
        const SizedBox(height: 16),
        SectionCard(
          title: 'Monitoring notice',
          subtitle: 'Every person reads and accepts this once, on first sign-in.',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              TextField(controller: _notice, minLines: 5, maxLines: 10, decoration: const InputDecoration(alignLabelWithHint: true)),
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                children: [
                  FilledButton(onPressed: () => widget.onSave({'monitoring_notice_text': _notice.text.trim()}, 'Notice saved.'), child: const Text('Save notice')),
                  TextButton(
                    onPressed: () {
                      setState(() => _notice.text = widget.settings.defaultNotice);
                      widget.onSave({'monitoring_notice_text': ''}, 'Default notice restored.');
                    },
                    child: const Text('Use the default text'),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              Text('Have your lawyer read the final wording before launch.', style: TextStyle(color: c.textMuted, fontSize: 12)),
            ],
          ),
        ),
      ],
    );
  }
}
