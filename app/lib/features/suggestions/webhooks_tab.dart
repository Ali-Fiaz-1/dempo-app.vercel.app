import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'suggestions_api.dart';

/// Settings > Webhooks: addresses DEMPO calls when an alert or a suggestion is created.
class WebhooksTab extends ConsumerStatefulWidget {
  const WebhooksTab({super.key});

  @override
  ConsumerState<WebhooksTab> createState() => _WebhooksTabState();
}

class _WebhooksTabState extends ConsumerState<WebhooksTab> {
  late Future<List<Webhook>> _future = ref.read(suggestionsApiProvider).webhooks();

  void _reload() {
    setState(() {
      _future = ref.read(suggestionsApiProvider).webhooks();
    });
  }

  Future<void> _run(Future<void> Function() action) async {
    try {
      await action();
      _reload();
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    }
  }

  Future<void> _add() async {
    final name = TextEditingController();
    final url = TextEditingController();
    final events = {'alert', 'suggestion'};
    final created = await showDialog<Webhook>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setLocal) => AlertDialog(
          title: const Text('Add a web address'),
          content: SizedBox(
            width: 420,
            child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
              TextField(controller: name, decoration: const InputDecoration(labelText: 'Name')),
              const SizedBox(height: 10),
              TextField(controller: url, decoration: const InputDecoration(labelText: 'Address (https://…)')),
              const SizedBox(height: 10),
              CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('New alerts'),
                value: events.contains('alert'),
                onChanged: (v) => setLocal(() => v! ? events.add('alert') : events.remove('alert')),
              ),
              CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('New Suggestions'),
                value: events.contains('suggestion'),
                onChanged: (v) => setLocal(() => v! ? events.add('suggestion') : events.remove('suggestion')),
              ),
            ]),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
            FilledButton(
              onPressed: () async {
                if (name.text.trim().isEmpty || events.isEmpty) return;
                try {
                  final hook = await ref.read(suggestionsApiProvider).addWebhook(name.text.trim(), url.text.trim(), events.toList());
                  if (context.mounted) Navigator.pop(context, hook);
                } catch (e) {
                  if (context.mounted) showMessage(context, friendlyError(e), error: true);
                }
              },
              child: const Text('Add'),
            ),
          ],
        ),
      ),
    );
    name.dispose();
    url.dispose();
    if (created == null || !mounted) return;
    _reload();
    await showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Secret key'),
        content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Text('Every message is signed with this key, so the other system can trust it. It is shown only now, so copy it. (For the technical person: header X-DEMPO-Signature, HMAC SHA-256.)'),
          const SizedBox(height: 12),
          SelectableText(created.secret ?? '', style: const TextStyle(fontFamily: 'monospace')),
        ]),
        actions: [
          TextButton(
            onPressed: () => Clipboard.setData(ClipboardData(text: created.secret ?? '')),
            child: const Text('Copy'),
          ),
          FilledButton(onPressed: () => Navigator.pop(context), child: const Text('Done')),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return ListView(padding: const EdgeInsets.only(top: 16), children: [
      SectionCard(
        title: 'Send alerts to other systems',
        subtitle: 'DEMPO sends a message to these web addresses when an alert or a suggestion is created. If one address fails, alerts still work.',
        trailing: FilledButton.icon(icon: const Icon(Icons.add_rounded, size: 16), label: const Text('Add'), onPressed: _add),
        child: FutureBuilder<List<Webhook>>(
          future: _future,
          builder: (context, snap) {
            if (snap.hasError) return ErrorView(message: friendlyError(snap.error!), onRetry: _reload);
            if (!snap.hasData) return const Padding(padding: EdgeInsets.all(20), child: Center(child: CircularProgressIndicator()));
            if (snap.data!.isEmpty) return const EmptyView(message: 'No web addresses yet.', icon: Icons.webhook_outlined);
            return Column(children: [
              for (final h in snap.data!)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(h.name),
                  subtitle: Text('${h.url}\n${h.events.join(', ')} · last call: ${h.lastStatus ?? 'never'}', style: TextStyle(color: c.textMuted, fontSize: 12)),
                  isThreeLine: true,
                  trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                    Switch(value: h.isActive, onChanged: (v) => _run(() => ref.read(suggestionsApiProvider).setWebhookActive(h, v))),
                    IconButton(tooltip: 'Send a test call', icon: const Icon(Icons.send_rounded, size: 18), onPressed: () => _run(() => ref.read(suggestionsApiProvider).testWebhook(h.id))),
                    IconButton(tooltip: 'Delete', icon: const Icon(Icons.delete_outline_rounded, size: 18), onPressed: () => _run(() => ref.read(suggestionsApiProvider).deleteWebhook(h.id))),
                  ]),
                ),
            ]);
          },
        ),
      ),
    ]);
  }
}
