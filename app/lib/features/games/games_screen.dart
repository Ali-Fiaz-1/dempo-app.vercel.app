import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../../shared/widgets.dart';
import 'game_2048.dart';
import 'game_memory.dart';
import 'game_snake.dart';

class GameBoard {
  GameBoard.fromJson(Map<String, dynamic> j)
      : game = j['game'] as String,
        enabled = j['enabled'] as bool? ?? true,
        myBest = j['my_best'] as int,
        myPlays = j['my_plays'] as int,
        top = (j['top'] as List).cast<Map<String, dynamic>>();

  final String game;
  final bool enabled;
  final int myBest;
  final int myPlays;
  final List<Map<String, dynamic>> top;
}

const _titles = {'snake': 'Snake', '2048': '2048', 'memory': 'Memory match'};
const _icons = {'snake': Icons.timeline, '2048': Icons.grid_4x4, 'memory': Icons.style_outlined};
const _blurbs = {
  'snake': 'Eat the dots. 10 points each.',
  '2048': 'Join equal numbers to reach 2048.',
  'memory': 'Find 8 pairs in few turns.',
};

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
    final c = context.colors;
    final board = _boards[_game];
    if (board != null && !board.enabled) {
      return ListView(padding: const EdgeInsets.all(24), children: [
        const PageHeader(title: 'Games', subtitle: 'Short breaks'),
        const SizedBox(height: 24),
        const EmptyState(title: 'Games are switched off', message: 'Your company has turned the break games off. Ask your administrator if you need them.', icon: Icons.sports_esports_outlined),
      ]);
    }
    final game = switch (_game) {
      'snake' => SnakeGame(key: const ValueKey('snake'), onFinished: _finished, best: board?.myBest ?? 0),
      '2048' => Game2048(key: const ValueKey('2048'), onFinished: _finished, best: board?.myBest ?? 0),
      _ => MemoryGame(key: const ValueKey('memory'), onFinished: _finished, best: board?.myBest ?? 0),
    };
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const PageHeader(title: 'Games', subtitle: 'Take a short break. Your best score is saved.'),
        const SizedBox(height: 14),
        CardGrid(minTileWidth: 200, maxColumns: 3, gap: 12, children: [
          for (final k in _titles.keys)
            _GameTile(title: _titles[k]!, blurb: _blurbs[k]!, icon: _icons[k]!, best: _boards[k]?.myBest ?? 0, selected: _game == k, onTap: () => setState(() => _game = k)),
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
                        contentPadding: EdgeInsets.zero,
                        leading: CircleAvatar(
                          radius: 14,
                          backgroundColor: i < 3 ? [const Color(0xFFF5B301), const Color(0xFF9AA7BD), const Color(0xFFCD7F32)][i] : c.surfaceHigh,
                          child: Text('${i + 1}', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w800, color: i < 3 ? Colors.black87 : c.textSecondary)),
                        ),
                        title: Text(board.top[i]['name'] as String, style: TextStyle(fontWeight: (board.top[i]['mine'] as bool) ? FontWeight.w800 : FontWeight.w500)),
                        trailing: Text('${board.top[i]['best']}', style: const TextStyle(fontWeight: FontWeight.w800)),
                      ),
                  ]),
          );
          final frame = Container(
            padding: const EdgeInsets.all(18),
            decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(AppRadius.lg), border: Border.all(color: c.border)),
            child: game,
          );
          return wide
              ? Row(crossAxisAlignment: CrossAxisAlignment.start, children: [Expanded(flex: 3, child: frame), const SizedBox(width: 20), Expanded(flex: 2, child: leaderboard)])
              : Column(children: [frame, const SizedBox(height: 16), leaderboard]);
        }),
        const SizedBox(height: 12),
        Text('Games are for your break time. Please keep work first.', textAlign: TextAlign.center, style: TextStyle(color: c.textMuted, fontSize: 12)),
      ],
    );
  }
}

class _GameTile extends StatelessWidget {
  const _GameTile({required this.title, required this.blurb, required this.icon, required this.best, required this.selected, required this.onTap});

  final String title;
  final String blurb;
  final IconData icon;
  final int best;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return InkWell(
      borderRadius: BorderRadius.circular(AppRadius.lg),
      onTap: onTap,
      child: AnimatedContainer(
        duration: AppMotion.fast,
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: selected ? AppColors.primary.withValues(alpha: 0.14) : c.surface,
          borderRadius: BorderRadius.circular(AppRadius.lg),
          border: Border.all(color: selected ? AppColors.primary : c.border, width: selected ? 1.6 : 1),
        ),
        child: Row(children: [
          Container(
            width: 44,
            height: 44,
            decoration: BoxDecoration(gradient: AppColors.brand, borderRadius: BorderRadius.circular(13)),
            child: Icon(icon, color: Colors.white),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(title, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15)),
              Text(blurb, maxLines: 2, overflow: TextOverflow.ellipsis, style: TextStyle(color: c.textMuted, fontSize: 12)),
              Text('Best: $best', style: TextStyle(color: c.textSecondary, fontSize: 12, fontWeight: FontWeight.w700)),
            ]),
          ),
        ]),
      ),
    );
  }
}

/// A small label and number, used above each game.
class StatPill extends StatelessWidget {
  const StatPill(this.label, this.value, {super.key});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
      decoration: BoxDecoration(color: c.surfaceHigh, borderRadius: BorderRadius.circular(AppRadius.md), border: Border.all(color: c.border)),
      child: Column(children: [
        Text(label.toUpperCase(), style: TextStyle(color: c.textMuted, fontSize: 10, letterSpacing: 1, fontWeight: FontWeight.w700)),
        Text(value, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18)),
      ]),
    );
  }
}

/// Four arrow buttons for phones and tablets (the games also answer to the keyboard).
class DPad extends StatelessWidget {
  const DPad({super.key, required this.onMove});

  final void Function(int dx, int dy) onMove;

  @override
  Widget build(BuildContext context) {
    Widget b(IconData i, int dx, int dy, String tip) => IconButton.filled(
          tooltip: tip,
          style: IconButton.styleFrom(backgroundColor: AppColors.primary.withValues(alpha: 0.18), foregroundColor: AppColors.primary, minimumSize: const Size(48, 48)),
          onPressed: () => onMove(dx, dy),
          icon: Icon(i),
        );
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
