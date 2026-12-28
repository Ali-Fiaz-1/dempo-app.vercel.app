import 'dart:async';
import 'dart:math';

import 'package:material_ui/material_ui.dart';

import '../../core/theme.dart';
import 'games_screen.dart';

/// Memory match: find the 8 pairs with as few turns as you can. Score = 500 minus 15 per turn minus 1 per second (at least 10).
class MemoryGame extends StatefulWidget {
  const MemoryGame({super.key, required this.onFinished, this.best = 0});

  final void Function(int score) onFinished;
  final int best;

  @override
  State<MemoryGame> createState() => _MemoryGameState();
}

class _MemoryGameState extends State<MemoryGame> {
  static const _icons = [Icons.star, Icons.favorite, Icons.bolt, Icons.cloud, Icons.pets, Icons.eco, Icons.coffee, Icons.rocket_launch];
  static const _tints = [Color(0xFFF5B301), Color(0xFFEF4565), Color(0xFF2F6BFF), Color(0xFF22B8E6), Color(0xFFD957C8), Color(0xFF14B88A), Color(0xFFF97316), Color(0xFF8B5CF6)];
  late List<int> _cards;
  final Set<int> _open = {};
  final Set<int> _done = {};
  int _turns = 0;
  int _seconds = 0;
  bool _locked = false;
  bool _won = false;
  int _score = 0;
  Timer? _clock;

  @override
  void initState() {
    super.initState();
    _restart();
  }

  @override
  void dispose() {
    _clock?.cancel();
    super.dispose();
  }

  void _restart() {
    _cards = [for (var i = 0; i < 8; i++) ...[i, i]]..shuffle(Random());
    _open.clear();
    _done.clear();
    _turns = 0;
    _seconds = 0;
    _won = false;
    _locked = false;
    _clock?.cancel();
    _clock = null;
    setState(() {});
  }

  void _flip(int i) {
    if (_locked || _won || _open.contains(i) || _done.contains(i)) return;
    _clock ??= Timer.periodic(const Duration(seconds: 1), (_) => setState(() => _seconds++)); // the clock starts with the first card
    setState(() => _open.add(i));
    if (_open.length < 2) return;
    _turns++;
    final pair = _open.toList();
    if (_cards[pair[0]] == _cards[pair[1]]) {
      setState(() {
        _done.addAll(pair);
        _open.clear();
      });
      if (_done.length == _cards.length) {
        _clock?.cancel();
        _score = max(10, 500 - _turns * 15 - _seconds);
        setState(() => _won = true);
        widget.onFinished(_score);
      }
    } else {
      _locked = true;
      Timer(const Duration(milliseconds: 700), () {
        if (!mounted) return;
        setState(() {
          _open.clear();
          _locked = false;
        });
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Column(children: [
      Wrap(alignment: WrapAlignment.center, crossAxisAlignment: WrapCrossAlignment.center, spacing: 10, runSpacing: 8, children: [
        StatPill('Turns', '$_turns'),
        StatPill('Time', '${_seconds}s'),
        StatPill('Best', '${widget.best}'),
        OutlinedButton.icon(onPressed: _restart, icon: const Icon(Icons.refresh, size: 18), label: const Text('New game')),
      ]),
      const SizedBox(height: 8),
      ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 380),
        child: AspectRatio(
          aspectRatio: 1,
          child: Stack(children: [
            GridView.count(
              crossAxisCount: 4,
              mainAxisSpacing: 8,
              crossAxisSpacing: 8,
              physics: const NeverScrollableScrollPhysics(),
              children: [
                for (var i = 0; i < _cards.length; i++)
                  InkWell(
                    borderRadius: BorderRadius.circular(10),
                    onTap: () => _flip(i),
                    child: AnimatedContainer(
                      duration: const Duration(milliseconds: 180),
                      decoration: BoxDecoration(
                        color: _done.contains(i) ? AppColors.accent.withValues(alpha: 0.25) : (_open.contains(i) ? AppColors.primary.withValues(alpha: 0.3) : c.surface),
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: c.border),
                      ),
                      child: (_open.contains(i) || _done.contains(i)) ? Icon(_icons[_cards[i]], size: 34, color: _tints[_cards[i]]) : Icon(Icons.help_outline, color: c.textMuted),
                    ),
                  ),
              ],
            ),
            if (_won)
              Container(
                decoration: BoxDecoration(color: c.background.withValues(alpha: 0.85), borderRadius: BorderRadius.circular(12)),
                alignment: Alignment.center,
                child: Text('You won: $_score points', style: context.text.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
              ),
          ]),
        ),
      ),
    ]);
  }
}
