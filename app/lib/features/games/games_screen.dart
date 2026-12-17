import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../shared/widgets.dart';
import 'game_2048.dart';
import 'game_memory.dart';
import 'game_snake.dart';

class GameBoard {
  GameBoard.fromJson(Map<String, dynamic> j)
      : game = j['game'] as String,
        myBest = j['my_best'] as int,
        myPlays = j['my_plays'] as int,
        top = (j['top'] as List).cast<Map<String, dynamic>>();

  final String game;
  final int myBest;
  final int myPlays;
  final List<Map<String, dynamic>> top;
}

const _titles = {'snake': 'Snake', '2048': '2048', 'memory': 'Memory match'};
const _icons = {'snake': Icons.timeline, '2048': Icons.grid_4x4, 'memory': Icons.style_outlined};

/// A short break: Snake, 2048 and Memory match, with a company leaderboard.
class GamesScreen extends ConsumerStatefulWidget {
  const GamesScreen({super.key});

  @override
  ConsumerState<GamesScreen> createState() => _GamesScreenState();
}

class _GamesScreenState extends ConsumerState<GamesScreen> {
  String _game = 'snake';
  Map<String, GameBoard> _boards = {};

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final list = await ref.read(apiClientProvider).get('/games') as List;
      if (mounted) setState(() => _boards = {for (final j in list) (j as Map<String, dynamic>)['game'] as String: GameBoard.fromJson(j)});
    } catch (_) {/* the games still work without the leaderboard */}
  }

  Future<void> _finished(int score) async {
    if (score <= 0) return;
    try {
      final j = await ref.read(apiClientProvider).post('/games/score', data: {'game': _game, 'score': score}) as Map<String, dynamic>;
      if (mounted) setState(() => _boards = {..._boards, _game: GameBoard.fromJson(j)});
    } catch (e) {
      if (mounted) showMessage(context, friendlyError(e), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final board = _boards[_game];
    final game = switch (_game) {
      'snake' => SnakeGame(key: const ValueKey('snake'), onFinished: _finished),
      '2048' => Game2048(key: const ValueKey('2048'), onFinished: _finished),
      _ => MemoryGame(key: const ValueKey('memory'), onFinished: _finished),
    };
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const PageHeader(title: 'Games', subtitle: 'Take a short break. Your best score is saved.'),
        const SizedBox(height: 12),
        Wrap(spacing: 8, children: [
          for (final k in _titles.keys)
            ChoiceChip(label: Text(_titles[k]!), avatar: Icon(_icons[k], size: 16), selected: _game == k, onSelected: (_) => setState(() => _game = k)),
        ]),
        const SizedBox(height: 16),
        LayoutBuilder(builder: (_, box) {
          final wide = box.maxWidth > 820;
          final leaderboard = SectionCard(
            title: 'Top 10: ${_titles[_game]}',
            subtitle: board == null ? null : 'Your best: ${board.myBest}  ·  played ${board.myPlays} times',
            child: board == null || board.top.isEmpty
                ? const Text('No scores yet. Be the first.')
                : Column(children: [
                    for (var i = 0; i < board.top.length; i++)
                      ListTile(
                        dense: true,
                        leading: CircleAvatar(radius: 13, child: Text('${i + 1}', style: const TextStyle(fontSize: 12))),
                        title: Text(board.top[i]['name'] as String, style: TextStyle(fontWeight: (board.top[i]['mine'] as bool) ? FontWeight.w700 : FontWeight.w400)),
                        trailing: Text('${board.top[i]['best']}', style: const TextStyle(fontWeight: FontWeight.w700)),
                      ),
                  ]),
          );
          return wide
              ? Row(crossAxisAlignment: CrossAxisAlignment.start, children: [Expanded(flex: 3, child: game), const SizedBox(width: 20), Expanded(flex: 2, child: leaderboard)])
              : Column(children: [game, const SizedBox(height: 16), leaderboard]);
        }),
      ],
    );
  }
}

/// Four arrow buttons for phones and tablets (the games also answer to the keyboard).
class DPad extends StatelessWidget {
  const DPad({super.key, required this.onMove});

  final void Function(int dx, int dy) onMove;

  @override
  Widget build(BuildContext context) {
    Widget b(IconData i, int dx, int dy, String tip) => IconButton.filledTonal(tooltip: tip, onPressed: () => onMove(dx, dy), icon: Icon(i));
    return Column(mainAxisSize: MainAxisSize.min, children: [
      b(Icons.keyboard_arrow_up, 0, -1, 'Up'),
      Row(mainAxisSize: MainAxisSize.min, children: [b(Icons.keyboard_arrow_left, -1, 0, 'Left'), const SizedBox(width: 44), b(Icons.keyboard_arrow_right, 1, 0, 'Right')]),
      b(Icons.keyboard_arrow_down, 0, 1, 'Down'),
    ]);
  }
}

/// Reads arrow keys and W A S D.
(int, int)? arrowOf(KeyEvent e) {
  if (e is! KeyDownEvent) return null;
  final k = e.logicalKey;
  if (k == LogicalKeyboardKey.arrowUp || k == LogicalKeyboardKey.keyW) return (0, -1);
  if (k == LogicalKeyboardKey.arrowDown || k == LogicalKeyboardKey.keyS) return (0, 1);
  if (k == LogicalKeyboardKey.arrowLeft || k == LogicalKeyboardKey.keyA) return (-1, 0);
  if (k == LogicalKeyboardKey.arrowRight || k == LogicalKeyboardKey.keyD) return (1, 0);
  return null;
}
