import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'face_api.dart';
import 'face_dialog.dart';

final myFaceProvider = FutureProvider.autoDispose<FaceStatus>((ref) => ref.watch(faceApiProvider).me());

/// "Face check-in" card on My profile: enrol or enrol again.
class FaceCard extends ConsumerWidget {
  const FaceCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final status = ref.watch(myFaceProvider);
    final c = context.colors;
    return SectionCard(
      title: 'Face check-in',
      subtitle: 'Your face is saved as numbers only. No photo or video is kept.',
      child: status.when(
        loading: () => const SizedBox(height: 40, child: Center(child: CircularProgressIndicator(strokeWidth: 2))),
        error: (e, _) => Text(friendlyError(e), style: const TextStyle(color: AppColors.danger)),
        data: (s) => Row(
          children: [
            Icon(s.enrolled ? Icons.verified_user_rounded : Icons.face_outlined, color: s.enrolled ? AppColors.accent : c.textMuted),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(s.enrolled ? 'Registered${s.enrolledAt == null ? '' : ' on ${DateFormat('d MMM yyyy').format(s.enrolledAt!)}'}' : 'Not registered yet', style: const TextStyle(fontWeight: FontWeight.w600)),
                  Text('Your branch uses: ${faceModeLabel(s.faceMode)}', style: TextStyle(color: c.textSecondary, fontSize: 13)),
                ],
              ),
            ),
            FilledButton.tonal(
              onPressed: () async {
                final done = await showFaceDialog(context, FaceMode.enrol);
                if (done == true) {
                  ref.invalidate(myFaceProvider);
                  if (context.mounted) AppToast.show(context, 'Your face is registered.', kind: ToastKind.success);
                }
              },
              child: Text(s.enrolled ? 'Register again' : 'Register my face'),
            ),
          ],
        ),
      ),
    );
  }
}
