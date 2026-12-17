import 'dart:async';
import 'dart:math';

import 'package:material_ui/material_ui.dart';

import '../../core/theme.dart';
import 'games_screen.dart';

/// Snake: eat the dots, do not hit the wall or yourself. 10 points per dot, it gets faster.
class SnakeGame extends StatefulWidget {
  const SnakeGame({super.key, required this.onFinished});

  final void Function(int score) onFinished;

  @override
  State<SnakeGame> createState() => _SnakeGameState();
}

class _SnakeGameState extends State<SnakeGame> {
  static const n = 20;
  final _rng = Random();
  final _focus = FocusNode();
  List<Point<int>> _snake = [];
  Point<int> _food = const Point(10, 10);
  (int, int) _dir = (1, 0);
  (int, int) _next = (1, 0);
  Timer? _timer;
  int _score = 0;
  bool _running = false;
  bool _over = false;

  @override
  void dispose() {
    _timer?.cancel();
    _focus.dispose();
    super.dispose();
  }

  void _start() {
    _snake = [const Point(6, 10), const Point(5, 10), const Point(4, 10)];
    _dir = _next = (1, 0);
    _score = 0;
    _over = false;
    _running = true;
    _placeFood();
    _schedule();
    _focus.requestFocus();
    setState(() {});
  }

  void _schedule() {
    _timer?.cancel();
    final ms = max(60, 150 - (_score ~/ 50) * 10);
    _timer = Timer.periodic(Duration(milliseconds: ms), (_) => _tick());
  }

  void _placeFood() {
    Point<int> p;
    do {
      p = Point(_rng.nextInt(n), _rng.nextInt(n));
    } while (_snake.contains(p));
    _food = p;
  }

  void _turn(int dx, int dy) {
    if (!_running) return;
    if (dx == -_dir.$1 && dy == -_dir.$2) return; // no turning back on yourself
    _next = (dx, dy);
  }

  void _tick() {
    _dir = _next;
    final head = Point(_snake.first.x + _dir.$1, _snake.first.y + _dir.$2);
    final eats = head == _food;
    final body = eats ? _snake : _snake.sublist(0, _snake.length - 1);
    if (head.x < 0 || head.y < 0 || head.x >= n || head.y >= n || body.contains(head)) {
      _timer?.cancel();
      setState(() {
        _running = false;
        _over = true;
      });
      widget.onFinished(_score);
      return;
    }
    setState(() {
      _snake = [head, ..._snake.take(eats ? _snake.length : _snake.length - 1)];
      if (eats) {
        _score += 10;
        _placeFood();
        if (_score % 50 == 0) _schedule();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Focus(
      focusNode: _focus,
      onKeyEvent: (_, e) {
        final a = arrowOf(e);
        if (a == null) return KeyEventResult.ignored;
        _turn(a.$1, a.$2);
        return KeyEventResult.handled;
      },
      child: Column(children: [
        Text('Score: $_score', style: context.text.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 8),
        ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 420),
          child: AspectRatio(
            aspectRatio: 1,
            child: GestureDetector(
              onTap: () => _focus.requestFocus(),
              onPanUpdate: (d) {
                if (d.delta.dx.abs() > d.delta.dy.abs()) {
                  if (d.delta.dx.abs() > 4) _turn(d.delta.dx > 0 ? 1 : -1, 0);
                } else if (d.delta.dy.abs() > 4) {
                  _turn(0, d.delta.dy > 0 ? 1 : -1);
                }
              },
              child: Stack(children: [
                CustomPaint(painter: _SnakePainter(_snake, _food, c.surface, c.border), size: Size.infinite),
                if (!_running)
                  Center(
                    child: Column(mainAxisSize: MainAxisSize.min, children: [
                      if (_over) Text('Game over: $_score', style: context.text.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
                      const SizedBox(height: 8),
                      FilledButton.icon(onPressed: _start, icon: const Icon(Icons.play_arrow), label: Text(_over ? 'Play again' : 'Start')),
                      const SizedBox(height: 6),
                      Text('Arrow keys, W A S D, or swipe', style: TextStyle(color: c.textMuted, fontSize: 12)),
                    ]),
                  ),
              ]),
            ),
          ),
        ),
        const SizedBox(height: 12),
        DPad(onMove: _turn),
      ]),
    );
  }
}

class _SnakePainter extends CustomPainter {
  _SnakePainter(this.snake, this.food, this.bg, this.line);

  final List<Point<int>> snake;
  final Point<int> food;
  final Color bg;
  final Color line;

  @override
  void paint(Canvas canvas, Size size) {
    final cell = size.width / _SnakeGameState.n;
    canvas.drawRRect(RRect.fromRectAndRadius(Offset.zero & size, const Radius.circular(12)), Paint()..color = bg);
    canvas.drawRRect(RRect.fromRectAndRadius(Offset.zero & size, const Radius.circular(12)), Paint()..color = line..style = PaintingStyle.stroke);
    canvas.drawCircle(Offset((food.x + 0.5) * cell, (food.y + 0.5) * cell), cell * 0.36, Paint()..color = AppColors.danger);
    for (var i = 0; i < snake.length; i++) {
      final p = snake[i];
      final r = RRect.fromRectAndRadius(Rect.fromLTWH(p.x * cell + 1, p.y * cell + 1, cell - 2, cell - 2), Radius.circular(cell * (i == 0 ? 0.4 : 0.25)));
      canvas.drawRRect(r, Paint()..color = i == 0 ? AppColors.accent : AppColors.accent.withValues(alpha: 0.75));
    }
  }

  @override
  bool shouldRepaint(covariant _SnakePainter old) => true;
}
