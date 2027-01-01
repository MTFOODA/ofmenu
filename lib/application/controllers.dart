import 'dart:async';

import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:uuid/uuid.dart';

import '../domain/catalog.dart';
import '../domain/repository.dart';

typedef Preferences = ({bool ar, bool dark});

class SettingsCubit extends Cubit<Preferences> {
  final SharedPreferences prefs;
  SettingsCubit(this.prefs)
    : super((
        ar: prefs.getBool('ar') ?? true,
        dark: prefs.getBool('dark') ?? false,
      ));
  void change({bool? ar, bool? dark}) {
    emit((ar: ar ?? state.ar, dark: dark ?? state.dark));
    prefs.setBool('ar', state.ar);
    prefs.setBool('dark', state.dark);
  }
}

class SessionCubit extends Cubit<String?> {
  final Repository repo;
  late final StreamSubscription<String?> subscription;
  SessionCubit(this.repo) : super(repo.userId) {
    subscription = repo.sessions.listen(
      emit,
      onError: (_) {
        emit(null);
      },
    );
  }
  @override
  Future<void> close() async {
    await subscription.cancel();
    return super.close();
  }
}

class BasketCubit extends Cubit<Basket> {
  BasketCubit() : super(Basket(const Uuid().v4(), []));
  void _change(List<Line> next) => emit(Basket(const Uuid().v4(), next));
  void add(Line line) => _change([...state.lines, line]);
  void change(int index, int qty) {
    final lines = [...state.lines];
    if (qty == 0) {
      lines.removeAt(index);
    } else {
      lines[index] = lines[index].withQuantity(qty);
    }
    _change(lines);
  }

  void clear() => _change([]);
}

sealed class Request {}

class Refresh extends Request {}

class SelectDay extends Request {
  final String? day;
  SelectDay(this.day);
}

class SelectScope extends Request {
  final String? rid, bid;
  SelectScope(this.rid, this.bid);
}

class Mutation extends Request {
  final String action;
  final Data input;
  final Completer<bool> result = Completer();
  Mutation(this.action, this.input);
}

typedef ScreenState = ({Catalog? catalog, bool busy, String? failure});

class WorkspaceBloc extends Bloc<Request, ScreenState> {
  final Repository repo;
  String? restaurant, branch, day;
  Timer? _timer;
  StreamSubscription<void>? _signals;
  Timer? _debounce;
  bool _pending = false;
  WorkspaceBloc(this.repo) : super((catalog: null, busy: true, failure: null)) {
    on<Request>(
      _handle,
      transformer: (events, mapper) => events.asyncExpand(mapper),
    );
    add(Refresh());
    if (repo case final OrderSignals signals) {
      _signals = signals.watchOrders().listen((_) {
        _debounce?.cancel();
        _debounce = Timer(const Duration(milliseconds: 250), () {
          if (!isClosed) add(Refresh());
        });
      });
    }
    _timer = Timer.periodic(const Duration(seconds: 15), (_) {
      if (!state.busy && !_pending) {
        add(Refresh());
      }
    });
  }
  Future<bool> run(String action, Data input) {
    if (_pending || isClosed) return Future.value(false);
    _pending = true;
    final op = Mutation(action, input);
    add(op);
    return op.result.future;
  }

  Future<void> _handle(Request event, Emitter<ScreenState> emit) async {
    if (event is SelectDay) day = event.day;
    final switching = event is SelectScope;
    if (switching) {
      restaurant = event.rid;
      branch = event.bid;
    }
    final last = switching ? null : state.catalog;
    if (event is! Refresh || last == null) {
      emit((catalog: last, busy: true, failure: null));
    }
    var committed = false;
    try {
      if (event is Mutation) {
        await repo.command(event.action, event.input);
        committed = true;
      }
      final next = await repo.load(restaurant, branch, day: day);
      emit((catalog: next, busy: false, failure: null));
    } catch (_) {
      emit((
        catalog: event is Mutation && !committed ? last : null,
        busy: false,
        failure: event is Mutation && !committed ? event.action : 'load',
      ));
    } finally {
      if (event is Mutation) {
        _pending = false;
        event.result.complete(committed);
      }
    }
  }

  @override
  Future<void> close() {
    _timer?.cancel();
    _debounce?.cancel();
    _signals?.cancel();
    return super.close();
  }
}
