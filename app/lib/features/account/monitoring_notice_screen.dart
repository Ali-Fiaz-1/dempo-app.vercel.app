import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';
import 'account_api.dart';

/// AUTH-11: shown once after the first sign-in. Until it is accepted no camera result is stored for the person.
class MonitoringNoticeScreen extends ConsumerStatefulWidget {
  const MonitoringNoticeScreen({super.key});

  @override
  ConsumerState<MonitoringNoticeScreen> createState() => _MonitoringNoticeScreenState();
}

class _MonitoringNoticeScreenState extends ConsumerState<MonitoringNoticeScreen> {
  String? _text;
  String? _error;
  bool _agree = false;
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final text = await ref.read(accountApiProvider).monitoringNotice();
      if (mounted) setState(() => _text = text);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _accept() async {
    setState(() => _saving = true);
    try {
      await ref.read(accountApiProvider).acceptMonitoringNotice();
      ref.read(authControllerProvider.notifier).noticeAccepted();
    } on ApiException catch (e) {
      if (mounted) {
        setState(() => _saving = false);
        AppToast.show(context, e.message, kind: ToastKind.error);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final me = ref.watch(currentUserProvider);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 560),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(28),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const BrandMark(size: 34),
                      const SizedBox(height: 24),
                      Text('Hello ${me.firstName}, before you start', style: context.text.headlineSmall?.copyWith(fontWeight: FontWeight.w700)),
                      const SizedBox(height: 6),
                      Text('Please read how DEMPO measures work.', style: TextStyle(color: c.textSecondary)),
                      const SizedBox(height: 20),
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.all(16),
                        decoration: BoxDecoration(
                          color: c.surfaceHigh,
                          borderRadius: BorderRadius.circular(AppRadius.md),
                          border: Border.all(color: c.border),
                        ),
                        child: _error != null
                            ? Text(_error!, style: const TextStyle(color: AppColors.danger))
                            : _text == null
                                ? const Skeleton(child: Column(children: [SkeletonBox(height: 12), SizedBox(height: 10), SkeletonBox(height: 12), SizedBox(height: 10), SkeletonBox(height: 12, width: 200)]))
                                : Row(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      const Padding(padding: EdgeInsets.only(top: 2, right: 12), child: Icon(Icons.shield_outlined, color: AppColors.primary)),
                                      Expanded(child: Text(_text!, style: const TextStyle(height: 1.5))),
                                    ],
                                  ),
                      ),
                      const SizedBox(height: 16),
                      CheckboxListTile(
                        value: _agree,
                        onChanged: _text == null ? null : (v) => setState(() => _agree = v ?? false),
                        controlAffinity: ListTileControlAffinity.leading,
                        contentPadding: EdgeInsets.zero,
                        title: const Text('I have read and understood this notice.'),
                      ),
                      const SizedBox(height: 8),
                      Row(
                        children: [
                          TextButton(onPressed: () => ref.read(authControllerProvider.notifier).logout(), child: const Text('Sign out')),
                          const Spacer(),
                          FilledButton(
                            onPressed: _agree && !_saving ? _accept : null,
                            child: _saving
                                ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                                : const Text('Continue'),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
