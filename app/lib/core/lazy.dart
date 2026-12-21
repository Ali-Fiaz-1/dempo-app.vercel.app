import 'package:material_ui/material_ui.dart';

/// Opens a page whose code is downloaded the first time it is needed (a Dart deferred library),
/// so the first screen loads faster. Shows a small spinner meanwhile and a Retry button if the download fails.
class LazyPage extends StatefulWidget {
  const LazyPage({super.key, required this.load, required this.build});

  final Future<void> Function() load;
  final Widget Function() build;

  @override
  State<LazyPage> createState() => _LazyPageState();
}

class _LazyPageState extends State<LazyPage> {
  late Future<void> _loading = widget.load();

  @override
  void didUpdateWidget(LazyPage oldWidget) {
    super.didUpdateWidget(oldWidget);
    // Flutter may reuse this State for another page: load that page's code, not the old one.
    if (oldWidget.load != widget.load) _loading = widget.load();
  }

  void _retry() => setState(() => _loading = widget.load());

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<void>(
      future: _loading,
      builder: (context, snapshot) {
        if (snapshot.connectionState == ConnectionState.done &&
            !snapshot.hasError) {
          try {
            return widget.build();
          } catch (_) {
            // The download finished but the code is not usable (a broken connection): show Try again, never a blank page.
            return _failed();
          }
        }
        if (snapshot.hasError) return _failed();
        return const Center(
          child: SizedBox(
            width: 28,
            height: 28,
            child: CircularProgressIndicator(strokeWidth: 3),
          ),
        );
      },
    );
  }

  Widget _failed() {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Text(
            'This page could not be loaded. Check your internet and try again.',
          ),
          const SizedBox(height: 12),
          FilledButton(onPressed: _retry, child: const Text('Try again')),
        ],
      ),
    );
  }
}
