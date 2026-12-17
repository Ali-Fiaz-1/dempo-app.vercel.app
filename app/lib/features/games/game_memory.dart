import 'dart:async';
import 'dart:math';

import 'package:material_ui/material_ui.dart';

import '../../core/theme.dart';

/// Memory match: find the 8 pairs with as few turns as you can. Score = 500 minus 15 per turn minus 1 per second (at least 10).
class MemoryGame extends StatefulWidget {
  const MemoryGame({super.key, required this.onFinished});

  final void Function(int score) onFinished;

  @override
  State<MemoryGame> createState() => _MemoryGameState();
}

class _MemoryGameState extends State<MemoryGame> {
  static const _icons = [Icons.star, Icons.favorite, Icons.bolt, Icons.cloud, Icons.pets, Icons.eco, Icons.coffee, Icons.rocket_launch];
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
    _clock = Timer.periodic(const Duration(seconds: 1), (_) => setState(() => _seconds++));
    setState(() {});
  }

  void _flip(int i) {
    if (_locked || _won || _open.contains(i) || _done.contains(i)) return;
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
      Row(mainAxisAlignment: MainAxisAlignment.center, children: [
        Text('Turns: $_turns   Time: ${_seconds}s', style: context.text.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(width: 16),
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
                      child: (_open.contains(i) || _done.contains(i)) ? Icon(_icons[_cards[i]], size: 32, color: _done.contains(i) ? AppColors.accent : AppColors.primary) : Icon(Icons.help_outline, color: c.textMuted),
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
