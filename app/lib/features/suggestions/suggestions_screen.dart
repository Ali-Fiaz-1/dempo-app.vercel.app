import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'suggestions_api.dart';

/// Part 4.3: AI suggestions for managers (AGNT-01, AGNT-05). Each one shows the priority, the evidence and the action;
/// it can be Accepted, Dismissed or marked Done with a note, and the history is kept.
class SuggestionsScreen extends ConsumerStatefulWidget {
  const SuggestionsScreen({super.key});

  @override
  ConsumerState<SuggestionsScreen> createState() => _SuggestionsScreenState();
}

class _SuggestionsScreenState extends ConsumerState<SuggestionsScreen> {
  String _status = 'new';
  int _page = 1;
  bool _running = false;
  late Future<SuggestionPage> _future = _load();

  Future<SuggestionPage> _load() => ref.read(suggestionsApiProvider).list(status: _status == 'all' ? null : _status, page: _page);

  void _reload({bool firstPage = true}) {
    if (firstPage) _page = 1;
    setState(() {
      _future = _load();
    });
  }

  Future<void> _run() async {
    setState(() => _running = true);
    try {
      final n = await ref.read(suggestionsApiProvider).run();
      if (mounted) showMessage(context, n == 0 ? 'No new suggestions. The rules found nothing new.' : '$n new suggestions.');
      _reload();
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    } finally {
      if (mounted) setState(() => _running = false);
    }
  }

  Future<void> _decide(Suggestion s, String status) async {
    final note = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(switch (status) {
          'accepted' => 'Accept this suggestion',
          'dismissed' => 'Dismiss this suggestion',
          _ => 'Mark as done',
        }),
        content: SizedBox(
          width: 380,
          child: TextField(controller: note, maxLength: 500, maxLines: 3, decoration: const InputDecoration(labelText: 'Note (optional)')),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Save')),
        ],
      ),
    );
    final text = note.text.trim();
    note.dispose();
    if (ok != true) return;
    try {
      await ref.read(suggestionsApiProvider).setStatus(s.id, status, text.isEmpty ? null : text);
      _reload(firstPage: false);
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final muted = TextStyle(color: context.colors.textMuted, fontSize: 12);
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        PageHeader(
          title: 'Suggestions',
          subtitle: 'Simple advice with the numbers behind it. Nothing changes unless you decide.',
          actions: [
            FilledButton.icon(
              icon: _running ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.auto_awesome_outlined, size: 16),
              label: const Text('Check now'),
              onPressed: _running ? null : _run,
            ),
          ],
        ),
        const SizedBox(height: 12),
        SegmentedButton<String>(
          segments: [for (final e in {'new': 'New', 'accepted': 'Accepted', 'done': 'Done', 'dismissed': 'Dismissed', 'all': 'All'}.entries) ButtonSegment(value: e.key, label: Text(e.value))],
          selected: {_status},
          showSelectedIcon: false,
          onSelectionChanged: (s) {
            _status = s.first;
            _reload();
          },
        ),
        const SizedBox(height: 16),
        FutureBuilder<SuggestionPage>(
          future: _future,
          builder: (context, snap) {
            if (snap.hasError) return ErrorView(message: friendlyError(snap.error!), onRetry: _reload);
            if (!snap.hasData) return const Padding(padding: EdgeInsets.all(40), child: Center(child: CircularProgressIndicator()));
            final data = snap.data!;
            if (data.items.isEmpty) return const EmptyView(message: 'No suggestions here. Press "Check now" to apply the rules.', icon: Icons.auto_awesome_outlined);
            final pages = (data.total / 25).ceil();
            return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              for (final s in data.items) Padding(padding: const EdgeInsets.only(bottom: 10), child: _SuggestionCard(s: s, onDecide: (st) => _decide(s, st))),
              if (pages > 1)
                Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                  IconButton(
                    onPressed: _page > 1
                        ? () {
                            _page--;
                            _reload(firstPage: false);
                          }
                        : null,
                    icon: const Icon(Icons.chevron_left_rounded),
                  ),
                  Text('Page $_page of $pages · ${data.total} suggestions', style: muted),
                  IconButton(
                    onPressed: _page < pages
                        ? () {
                            _page++;
                            _reload(firstPage: false);
                          }
                        : null,
                    icon: const Icon(Icons.chevron_right_rounded),
                  ),
                ]),
            ]);
          },
        ),
      ],
    );
  }
}

class _SuggestionCard extends StatelessWidget {
  const _SuggestionCard({required this.s, required this.onDecide});

  final Suggestion s;
  final ValueChanged<String> onDecide;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final color = priorityColor(s.priority);
    return Container(
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), border: Border.all(color: c.border)),
      child: IntrinsicHeight(
        child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Container(width: 4, color: color),
          Expanded(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Wrap(spacing: 8, runSpacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
                  Text(s.title, style: const TextStyle(fontWeight: FontWeight.w600)),
                  AppBadge('${s.priority[0].toUpperCase()}${s.priority.substring(1)} priority', color: color),
                  if (s.status != 'new') AppBadge(suggestionStatuses[s.status]!, color: s.status == 'dismissed' ? c.textMuted : AppColors.accent),
                ]),
                const SizedBox(height: 8),
                for (final line in s.evidence) Padding(padding: const EdgeInsets.only(bottom: 2), child: Text('• $line', style: TextStyle(color: c.textSecondary, fontSize: 13))),
                const SizedBox(height: 6),
                Text.rich(TextSpan(children: [
                  TextSpan(text: 'Recommended: ', style: TextStyle(color: c.textMuted, fontSize: 13)),
                  TextSpan(text: s.action, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
                ])),
                const SizedBox(height: 6),
                Text('${s.branchName} · rule ${s.rule} · ${DateFormat('d MMM, h:mm a').format(s.createdAt)}', style: TextStyle(color: c.textMuted, fontSize: 11)),
                if (s.history.isNotEmpty) ...[
                  const SizedBox(height: 6),
                  for (final h in s.history)
                    Text(
                      '${suggestionStatuses[h['status']] ?? h['status']} by ${h['by']}${(h['note'] as String?)?.isNotEmpty == true ? ': ${h['note']}' : ''}',
                      style: TextStyle(color: c.textMuted, fontSize: 12),
                    ),
                ],
                if (s.status == 'new' || s.status == 'accepted') ...[
                  const SizedBox(height: 10),
                  Wrap(spacing: 8, runSpacing: 8, children: [
                    if (s.status == 'new') FilledButton.tonal(onPressed: () => onDecide('accepted'), child: const Text('Accept')),
                    OutlinedButton(onPressed: () => onDecide('done'), child: const Text('Mark done')),
                    if (s.status == 'new') TextButton(onPressed: () => onDecide('dismissed'), child: const Text('Dismiss')),
                  ]),
                ],
              ]),
            ),
          ),
        ]),
      ),
    );
  }
}

final _predictionProvider = FutureProvider.autoDispose<Prediction>((ref) => ref.watch(suggestionsApiProvider).myPrediction());

/// Dashboard card for an employee: the expected score for the next 7 days from the last 14 working days (AGNT-03).
class PredictionCard extends ConsumerWidget {
  const PredictionCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    final p = ref.watch(_predictionProvider);
    return SectionCard(
      title: 'Expected next week',
      subtitle: 'From the trend of your last 14 working days',
      child: p.when(
        loading: () => const Padding(padding: EdgeInsets.all(12), child: LinearProgressIndicator()),
        error: (e, _) => Text(friendlyError(e), style: TextStyle(color: c.textMuted)),
        data: (v) {
          if (!v.enoughData) return Text('Not enough data yet: ${v.days} of ${v.needed} working days scored.', style: TextStyle(color: c.textMuted));
          final label = v.label ?? 'stable';
          final color = switch (label) {
            'improving' => AppColors.accent,
            'declining' => AppColors.danger,
            _ => AppColors.info,
          };
          return Row(children: [
            Text(v.expected!.toStringAsFixed(1), style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w700)),
            const SizedBox(width: 12),
            AppBadge('${label[0].toUpperCase()}${label.substring(1)}', color: color),
          ]);
        },
      ),
    );
  }
}
