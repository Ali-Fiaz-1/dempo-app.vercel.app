import 'dart:async';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/save_file.dart';
import '../../shared/widgets.dart';
import '../auth/auth_controller.dart';

class ChatMessage {
  ChatMessage.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        body = j['body'] as String,
        at = DateTime.parse(j['created_at'] as String),
        mine = j['mine'] as bool,
        canDelete = j['can_delete'] as bool,
        senderName = ((j['sender'] as Map)['nickname'] ?? (j['sender'] as Map)['full_name']) as String,
        senderAvatar = (j['sender'] as Map)['avatar_url'] as String?,
        file = j['attachment'] == null ? null : ChatFile.fromJson(j['attachment'] as Map<String, dynamic>);

  final String id;
  final String body;
  final DateTime at;
  final bool mine;
  final bool canDelete;
  final String senderName;
  final String? senderAvatar;
  final ChatFile? file;
}

/// A file sent with a message.
class ChatFile {
  ChatFile.fromJson(Map<String, dynamic> j)
      : filename = j['filename'] as String,
        size = j['size_bytes'] as int,
        isImage = j['is_image'] as bool;

  final String filename;
  final int size;
  final bool isImage;

  String get sizeText => size >= 1024 * 1024 ? '${(size / 1024 / 1024).toStringAsFixed(1)} MB' : '${(size / 1024).ceil()} KB';
}

class ChatPerson {
  ChatPerson.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        name = (j['nickname'] ?? j['full_name']) as String,
        fullName = j['full_name'] as String,
        avatar = j['avatar_url'] as String?,
        branch = j['branch_name'] as String?;

  final String id;
  final String name;
  final String fullName;
  final String? avatar;
  final String? branch;
}

/// Team chat: Everyone, My branch, or one colleague. The list refreshes every few seconds.
class ChatScreen extends ConsumerStatefulWidget {
  const ChatScreen({super.key});

  @override
  ConsumerState<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends ConsumerState<ChatScreen> {
  String _channel = 'all';
  ChatPerson? _with;
  List<ChatMessage> _messages = [];
  String? _error;
  bool _loading = true;
  bool _sending = false;
  Timer? _timer;
  final _input = TextEditingController();
  final _scroll = ScrollController();
  final _focus = FocusNode();

  @override
  void initState() {
    super.initState();
    _load();
    _timer = Timer.periodic(const Duration(seconds: 4), (_) => _poll());
  }

  @override
  void dispose() {
    _timer?.cancel();
    _input.dispose();
    _scroll.dispose();
    _focus.dispose();
    super.dispose();
  }

  Map<String, dynamic> _query({String? after}) => {'channel': _channel, 'with_user': _with?.id, 'after': after};

  Future<List<ChatMessage>> _fetch({String? after}) async {
    final list = await ref.read(apiClientProvider).get('/chat/messages', query: _query(after: after)) as List;
    return list.map((e) => ChatMessage.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
      _messages = [];
    });
    try {
      final m = await _fetch();
      if (!mounted) return;
      setState(() {
        _messages = m;
        _loading = false;
      });
      _toEnd();
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = friendlyError(e);
          _loading = false;
        });
      }
    }
  }

  Future<void> _poll() async {
    if (_loading || _error != null || _sending) return;
    final channel = _channel, person = _with?.id;
    try {
      final fresh = await _fetch(after: _messages.isEmpty ? null : _messages.last.at.toUtc().toIso8601String());
      if (!mounted || channel != _channel || person != _with?.id) return;
      final have = _messages.map((m) => m.id).toSet();
      final add = fresh.where((m) => !have.contains(m.id)).toList();
      if (add.isEmpty) return;
      final atEnd = !_scroll.hasClients || _scroll.position.pixels >= _scroll.position.maxScrollExtent - 80;
      setState(() => _messages = [..._messages, ...add]);
      if (atEnd) _toEnd();
    } catch (_) {/* try again at the next tick */}
  }

  void _toEnd() => WidgetsBinding.instance.addPostFrameCallback((_) {
        if (_scroll.hasClients) _scroll.jumpTo(_scroll.position.maxScrollExtent);
      });

  Future<void> _send() async {
    final text = _input.text.trim();
    if (text.isEmpty || _sending) return;
    setState(() => _sending = true);
    try {
      final j = await ref.read(apiClientProvider).post('/chat/messages', data: {'channel': _channel, 'recipient_id': _with?.id, 'body': text}) as Map<String, dynamic>;
      _input.clear();
      if (mounted) setState(() => _messages = [..._messages, ChatMessage.fromJson(j)]);
      _toEnd();
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    } finally {
      if (mounted) {
        setState(() => _sending = false);
        _focus.requestFocus();
      }
    }
  }

  static const _types = ['pdf', 'jpg', 'jpeg', 'png', 'webp', 'docx', 'xlsx', 'pptx', 'txt', 'csv'];

  Future<void> _attach() async {
    if (_sending) return;
    final picked = await FilePicker.pickFiles(type: FileType.custom, allowedExtensions: _types);
    final file = picked.firstOrNull;
    if (file == null || !mounted) return;
    final bytes = await file.readAsBytes();
    if (bytes.length > 5 * 1024 * 1024) {
      if (mounted) showMessage(context, 'This file is larger than 5 MB.', error: true);
      return;
    }
    setState(() => _sending = true);
    try {
      final j = await ref.read(apiClientProvider).upload(
        '/chat/messages/file',
        fileName: file.name,
        bytes: bytes,
        fields: {'channel': _channel, if (_with != null) 'recipient_id': _with!.id, 'body': _input.text.trim()},
      ) as Map<String, dynamic>;
      _input.clear();
      if (mounted) setState(() => _messages = [..._messages, ChatMessage.fromJson(j)]);
      _toEnd();
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _delete(ChatMessage m) async {
    try {
      await ref.read(apiClientProvider).delete('/chat/messages/${m.id}');
      if (mounted) setState(() => _messages = _messages.where((x) => x.id != m.id).toList());
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    }
  }

  Future<void> _pickPerson() async {
    final api = ref.read(apiClientProvider);
    final people = ((await api.get('/chat/people')) as List).map((e) => ChatPerson.fromJson(e as Map<String, dynamic>)).toList();
    if (!mounted) return;
    final picked = await showDialog<ChatPerson>(
      context: context,
      builder: (ctx) {
        var filter = '';
        return StatefulBuilder(builder: (ctx, set) {
          final shown = people.where((p) => p.fullName.toLowerCase().contains(filter.toLowerCase()) || p.name.toLowerCase().contains(filter.toLowerCase())).toList();
          return AlertDialog(
            title: const Text('Write to a colleague'),
            content: SizedBox(
              width: 380,
              height: 420,
              child: Column(children: [
                TextField(autofocus: true, decoration: const InputDecoration(prefixIcon: Icon(Icons.search), hintText: 'Search by name'), onChanged: (v) => set(() => filter = v)),
                const SizedBox(height: 8),
                Expanded(
                  child: ListView(children: [
                    for (final p in shown)
                      ListTile(
                        leading: AppAvatar(name: p.fullName, url: p.avatar, size: 36),
                        title: Text(p.name),
                        subtitle: Text([if (p.name != p.fullName) p.fullName, if (p.branch != null) p.branch!].join(' · ')),
                        onTap: () => Navigator.pop(ctx, p),
                      ),
                  ]),
                ),
              ]),
            ),
            actions: [TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel'))],
          );
        });
      },
    );
    if (picked != null) {
      setState(() {
        _channel = 'dm';
        _with = picked;
      });
      _load();
    }
  }

  void _setChannel(String channel) {
    if (_channel == channel) return;
    setState(() {
      _channel = channel;
      _with = null;
    });
    _load();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final hasBranch = ref.watch(currentUserProvider).branch != null;
    final title = _channel == 'all' ? 'Everyone' : (_channel == 'branch' ? 'My branch' : _with?.name ?? '');
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const PageHeader(title: 'Team chat', subtitle: 'Talk with your colleagues. Messages are kept on the company server.'),
          const SizedBox(height: 12),
          Wrap(spacing: 8, runSpacing: 8, children: [
            ChoiceChip(label: const Text('Everyone'), avatar: const Icon(Icons.public, size: 16), selected: _channel == 'all', onSelected: (_) => _setChannel('all')),
            if (hasBranch) ChoiceChip(label: const Text('My branch'), avatar: const Icon(Icons.apartment, size: 16), selected: _channel == 'branch', onSelected: (_) => _setChannel('branch')),
            ChoiceChip(
              label: Text(_channel == 'dm' ? 'Chat with $title' : 'Direct message'),
              avatar: const Icon(Icons.chat_bubble_outline, size: 16),
              selected: _channel == 'dm',
              onSelected: (_) => _pickPerson(),
            ),
          ]),
          const SizedBox(height: 12),
          Expanded(
            child: Container(
              decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(14), border: Border.all(color: c.border)),
              child: Column(children: [
                Expanded(
                  child: _error != null
                      ? ErrorView(message: _error!, onRetry: _load)
                      : _loading
                          ? const Center(child: CircularProgressIndicator())
                          : _messages.isEmpty
                              ? const EmptyView(message: 'No messages yet. Say hello.', icon: Icons.forum_outlined)
                              : ListView.builder(
                                  controller: _scroll,
                                  padding: const EdgeInsets.all(16),
                                  itemCount: _messages.length,
                                  itemBuilder: (_, i) => _Bubble(message: _messages[i], onDelete: () => _delete(_messages[i]), showName: _channel != 'dm', first: i == 0 || _day(_messages[i - 1].at) != _day(_messages[i].at)),
                                ),
                ),
                const Divider(height: 1),
                Padding(
                  padding: const EdgeInsets.all(10),
                  child: Row(children: [
                    Expanded(
                      child: CallbackShortcuts(
                        bindings: {const SingleActivator(LogicalKeyboardKey.enter): _send},
                        child: TextField(
                          controller: _input,
                          focusNode: _focus,
                          maxLength: 1000,
                          maxLines: 3,
                          minLines: 1,
                          decoration: InputDecoration(hintText: 'Message to $title', counterText: '', isDense: true),
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    IconButton(tooltip: 'Attach a file (picture, PDF, Office file, up to 5 MB)', onPressed: _sending ? null : _attach, icon: const Icon(Icons.attach_file_rounded)),
                    IconButton.filled(tooltip: 'Send', onPressed: _sending ? null : _send, icon: const Icon(Icons.send_rounded)),
                  ]),
                ),
              ]),
            ),
          ),
        ],
      ),
    );
  }

  static String _day(DateTime t) => DateFormat('yyyy-MM-dd').format(t.toLocal());
}

class _Bubble extends ConsumerWidget {
  const _Bubble({required this.message, required this.onDelete, required this.showName, required this.first});

  final ChatMessage message;
  final VoidCallback onDelete;
  final bool showName;
  final bool first;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    final m = message;
    final time = DateFormat('h:mm a').format(m.at.toLocal());
    final bubble = Container(
      constraints: const BoxConstraints(maxWidth: 520),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: m.mine ? AppColors.primary.withValues(alpha: 0.22) : c.background,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: m.mine ? AppColors.primary.withValues(alpha: 0.4) : c.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (showName && !m.mine) Text(m.senderName, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12, color: AppColors.info)),
          if (m.file != null) _FileView(messageId: m.id, file: m.file!),
          if (m.body.isNotEmpty) SelectableText(m.body),
          const SizedBox(height: 2),
          Text(time, style: TextStyle(fontSize: 10, color: c.textMuted)),
        ],
      ),
    );
    return Column(
      children: [
        if (first)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 8),
            child: Text(DateFormat('EEEE, d MMMM').format(m.at.toLocal()), style: TextStyle(color: c.textMuted, fontSize: 12)),
          ),
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 3),
          child: Row(
            mainAxisAlignment: m.mine ? MainAxisAlignment.end : MainAxisAlignment.start,
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              if (!m.mine) ...[AppAvatar(name: m.senderName, url: m.senderAvatar, size: 28), const SizedBox(width: 8)],
              Flexible(child: bubble),
              if (m.canDelete) IconButton(tooltip: 'Delete message', iconSize: 16, visualDensity: VisualDensity.compact, onPressed: onDelete, icon: Icon(Icons.delete_outline, color: c.textMuted)),
            ],
          ),
        ),
      ],
    );
  }
}

/// A picture shows as a small preview; any other file as a tile. Both download with the sign-in, so only people in the chat can open them.
class _FileView extends ConsumerStatefulWidget {
  const _FileView({required this.messageId, required this.file});

  final String messageId;
  final ChatFile file;

  @override
  ConsumerState<_FileView> createState() => _FileViewState();
}

class _FileViewState extends ConsumerState<_FileView> {
  Uint8List? _bytes;
  bool _failed = false;

  @override
  void initState() {
    super.initState();
    if (widget.file.isImage) _loadPreview();
  }

  Future<List<int>> _fetch() => ref.read(apiClientProvider).download('/chat/messages/${widget.messageId}/file');

  Future<void> _loadPreview() async {
    try {
      final data = await _fetch();
      if (mounted) setState(() => _bytes = Uint8List.fromList(data));
    } catch (_) {
      if (mounted) setState(() => _failed = true);
    }
  }

  Future<void> _save() async {
    try {
      saveFile(widget.file.filename, _bytes ?? await _fetch());
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final f = widget.file;
    if (f.isImage && !_failed) {
      return Padding(
        padding: const EdgeInsets.only(bottom: 6),
        child: _bytes == null
            ? Container(width: 220, height: 140, alignment: Alignment.center, child: const CircularProgressIndicator(strokeWidth: 2))
            : InkWell(
                onTap: _save,
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(8),
                  child: Image.memory(_bytes!, width: 260, fit: BoxFit.cover, semanticLabel: f.filename),
                ),
              ),
      );
    }
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: InkWell(
        onTap: _save,
        borderRadius: BorderRadius.circular(8),
        child: Container(
          padding: const EdgeInsets.all(10),
          decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(8), border: Border.all(color: c.border)),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.insert_drive_file_outlined),
              const SizedBox(width: 8),
              Flexible(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(f.filename, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600)),
                    Text(f.sizeText, style: TextStyle(fontSize: 11, color: c.textMuted)),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              const Icon(Icons.download_outlined, size: 18),
            ],
          ),
        ),
      ),
    );
  }
}
