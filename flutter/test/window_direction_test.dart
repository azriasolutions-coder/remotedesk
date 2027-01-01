import 'dart:io';
import 'dart:ui' as ui;

import 'package:desktop_multi_window/desktop_multi_window.dart';
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_hbb/common.dart';
import 'package:flutter_hbb/common/formatter/id_formatter.dart';
import 'package:flutter_hbb/consts.dart';
import 'package:flutter_hbb/desktop/pages/remote_page.dart';
import 'package:flutter_hbb/generated_bridge.dart';
import 'package:flutter_hbb/main.dart' show windowApp;
import 'package:flutter_hbb/models/model.dart';
import 'package:flutter_hbb/models/platform_model.dart';
import 'package:flutter_hbb/utils/image.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';
import 'package:provider/provider.dart';
import 'package:window_manager/window_manager.dart';

/// Only the language that was chosen in the settings of the program.
class _Binding extends Fake implements RustdeskImpl {
  _Binding(this.language);
  final String language;

  @override
  String mainGetLocalOption({required String key, dynamic hint}) =>
      key == kCommConfKeyLang ? language : '';
}

void choose(String language) =>
    platformFFI.setBindingForTesting(_Binding(language));

/// A picture of 400 x 320 in a window of 200 x 160, so it has to be scrolled.
class _Canvas extends ChangeNotifier implements CanvasModel {
  @override
  final viewStyle = ViewStyle(
      style: kRemoteViewStyleOriginal,
      width: 200,
      height: 160,
      displayWidth: 400,
      displayHeight: 320);
  @override
  final scrollStyle = ScrollStyle.scrollbar;
  @override
  final imageOverflow = true.obs;
  @override
  final scrollHorizontal = ScrollController();
  @override
  final scrollVertical = ScrollController();
  @override
  double get scale => 1;
  @override
  Size get size => const Size(200, 160);
  @override
  int getDisplayWidth() => 400;
  @override
  int getDisplayHeight() => 320;
  @override
  void updateScrollPercent() {}
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _Image extends ChangeNotifier implements ImageModel {
  @override
  bool get useTextureRender => false;
  @override
  ui.Image? get image => null;
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _Peer extends Fake implements FfiModel {
  @override
  final pi = PeerInfo();
  @override
  bool get isPeerLinux => false;
}

class _FFI extends Fake implements FFI {
  @override
  final ffiModel = _Peer();
}

/// A window whose texts are Hebrew or English.
Widget windowOf(TextDirection direction, Widget Function(BuildContext) content) =>
    MaterialApp(
        home: Directionality(
            textDirection: direction, child: Builder(builder: content)));

Finder edge(MouseCursor cursor) => find
    .byWidgetPredicate((w) => w is MouseRegion && w.cursor == cursor)
    .first;

void main() {
  const rtl = TextDirection.rtl, ltr = TextDirection.ltr;
  late BuildContext inside;
  final content = Builder(builder: (context) {
    inside = context;
    return const Text('x');
  });

  testWidgets('direction: a window follows the language that was chosen',
      (tester) async {
    choose('he');
    await tester.pumpWidget(windowApp('', content, ThemeMode.light));
    expect(Directionality.of(inside), rtl);
  });

  testWidgets('direction: an open window follows when another one is chosen',
      (tester) async {
    choose('en');
    await tester.pumpWidget(windowApp('', content, ThemeMode.light));
    expect(Directionality.of(inside), ltr);
    choose('he');
    reloadCurrentWindow();
    await tester.pump();
    expect(Directionality.of(inside), rtl);
    choose('en');
    reloadCurrentWindow();
    await tester.pump();
    expect(Directionality.of(inside), ltr);
  });

  test('direction: of every language that is written from right to left', () {
    of(String chosen, String computer) =>
        directionOfLanguage(chosen: chosen, ofTheComputer: computer);
    for (final chosen in ['he', 'ar', 'fa', 'ur']) {
      expect(of(chosen, 'en_US'), rtl, reason: chosen);
    }
    for (final computer in ['he_IL', 'he-IL', 'iw_IL', 'ar_EG']) {
      expect(of('', computer), rtl, reason: computer);
    }
  });

  test('direction control: every other language stays as it is', () {
    of(String chosen, String computer) =>
        directionOfLanguage(chosen: chosen, ofTheComputer: computer);
    for (final chosen in ['en', 'fr', 'zh-cn', 'pt-br', 'hu', 'hr']) {
      expect(of(chosen, 'he_IL'), ltr, reason: chosen);
    }
    expect(of('', 'en_US'), ltr);
    expect(of('', ''), ltr);
  });

  for (final direction in [rtl, ltr]) {
    final name = direction == rtl ? 'direction:' : 'direction control:';
    for (final (kind, area) in <(String, Widget Function(Widget))>[
      ('first', (window) => DragToResizeArea(child: window)),
      (
        'second',
        (window) => SubWindowDragToResizeArea(windowId: 1, child: window)
      ),
    ]) {
      testWidgets('$name the edges keep their sides, $kind kind of window',
          (tester) async {
        await tester.pumpWidget(windowOf(direction,
            (context) => edgesKeepTheirSides(context, content, area)));
        final middle = tester.getCenter(find.byType(MaterialApp)).dx;
        double at(MouseCursor cursor) => tester.getCenter(edge(cursor)).dx;
        expect(at(SystemMouseCursors.resizeLeft), lessThan(middle));
        expect(at(SystemMouseCursors.resizeRight), greaterThan(middle));
        expect(at(SystemMouseCursors.resizeUpLeft), lessThan(middle));
        expect(at(SystemMouseCursors.resizeDownRight), greaterThan(middle));
        expect(Directionality.of(inside), direction);
      });
    }

    testWidgets('$name the picture of the other computer starts on the left',
        (tester) async {
      const pointer = Key('the mouse pointer of the other computer');
      await tester.pumpWidget(windowOf(
          direction,
          (context) => Align(
              alignment: Alignment.topLeft,
              child: SizedBox(
                  width: 200,
                  height: 160,
                  child: MultiProvider(
                    providers: [
                      ChangeNotifierProvider<ImageModel>(
                          create: (_) => _Image()),
                      ChangeNotifierProvider<CanvasModel>(
                          create: (_) => _Canvas()),
                    ],
                    child: alwaysLeftToRight(Stack(children: [
                      ImagePaint(
                        ffi: _FFI(),
                        id: 'direction',
                        zoomCursor: false.obs,
                        cursorOverImage: false.obs,
                        keyboardEnabled: true.obs,
                        remoteCursorMoved: false.obs,
                      ),
                      const SizedBox.shrink(key: pointer),
                    ])),
                  )))));
      final picture = find.byWidgetPredicate(
          (w) => w is CustomPaint && w.painter is ImagePainter);
      expect(tester.getSize(picture), const Size(400, 320));
      expect(tester.getTopLeft(picture).dx, 0);
      expect(tester.getTopLeft(find.byKey(pointer)).dx, 0);
    });
  }

  // Where the eye finds the first and the last sign of a text in a line of this direction.
  (double, double) firstAndLast(String text, String shown, TextDirection line) {
    final painter = TextPainter(
        text: TextSpan(text: shown, style: const TextStyle(fontSize: 20)),
        textDirection: line)
      ..layout();
    double of(int i) => painter
        .getBoxesForSelection(
            TextSelection(baseOffset: i, extentOffset: i + 1))
        .first
        .left;
    final start = shown.indexOf(text);
    final found = (of(start), of(start + text.length - 1));
    painter.dispose();
    return found;
  }

  for (final text in [formatID('440343062'), '440343062@office']) {
    test('direction: "$text" is read from left to right in Hebrew', () {
      choose('he');
      final (first, last) = firstAndLast(text, keepOrder(text), rtl);
      expect(first, lessThan(last));
    });

    test('direction control: "$text" is left alone in English', () {
      choose('en');
      expect(keepOrder(text), text);
      // And it really would be turned round without it.
      final (first, last) = firstAndLast(text, text, rtl);
      expect(first, greaterThan(last));
    });
  }

  // Is every sign of the text right of the one before it, line by line?
  bool inOrder(String text, String shown,
      List<TextBox> Function(TextSelection) boxesOf) {
    final start = shown.indexOf(text);
    expect(start, isNonNegative, reason: shown);
    Rect? last;
    for (var i = start; i < start + text.length; i++) {
      if (shown[i] == ' ') continue;
      final box = boxesOf(TextSelection(baseOffset: i, extentOffset: i + 1))
          .first
          .toRect();
      if (last != null && box.top == last.top && box.left <= last.left) {
        return false;
      }
      last = box;
    }
    return true;
  }

  // As `pk_to_fingerprint` writes it. Both lines begin with a group of digits alone.
  const line1 = '2182 a608 6a4f 11aa 90ce 4471 08bf c3d2';
  const line2 = '7045 e19b 3318 bb0a 5f6e 2c94 d871 6603';
  const fingerprint = '$line1 $line2';

  test('direction: each line of a fingerprint keeps its order in Hebrew', () {
    choose('he');
    final lines = fingerprintLines(fingerprint).split('\n');
    expect(lines.length, 2);
    for (final (k, line) in [line1, line2].indexed) {
      final painter = TextPainter(
          text: TextSpan(
              text: lines[k], style: const TextStyle(fontSize: 10)),
          textDirection: rtl)
        ..layout();
      expect(inOrder(line, lines[k], painter.getBoxesForSelection), true,
          reason: line);
      painter.dispose();
    }
  });

  test('direction control: a fingerprint is left alone in English', () {
    choose('en');
    expect(fingerprintLines(fingerprint), '$line1\n$line2');
    expect(fingerprintLines('2182 a608'), '2182 a608');
    expect(fingerprintLines(''), 'N/A');
  });

  for (final direction in [rtl, ltr]) {
    final name = direction == rtl ? 'direction:' : 'direction control:';
    testWidgets('$name the fingerprint in the settings, without hidden signs',
        (tester) async {
      choose(direction == rtl ? 'he' : 'en');
      await tester.pumpWidget(windowOf(
          direction,
          (context) => Align(
              alignment: Alignment.topLeft,
              child: DefaultTextStyle(
                  style: const TextStyle(fontSize: 8),
                  child: fingerprintWithLabel(
                      direction == rtl ? 'טביעת אצבע' : 'Fingerprint',
                      fingerprint)))));
      final found = find.textContaining(line1, findRichText: true);
      expect(found, findsOneWidget);
      final text = tester.renderObject<RenderParagraph>(found);
      final shown = text.text.toPlainText();
      expect(shown.contains(RegExp('[\u2066-\u2069]')), false);
      expect(inOrder(fingerprint, shown, text.getBoxesForSelection), true);
    });
  }

  test('direction: the name in the approval window keeps its order', () {
    choose('he');
    const name = '7@office';
    final (first, last) = firstAndLast(name, nameOfTheOtherSide(name), rtl);
    expect(first, lessThan(last));
  });

  test('direction: no hidden signs in the name of the other side', () {
    choose('en');
    expect(nameOfTheOtherSide('ab\u202Edc\u202C\u2067x\u2069'), 'abdcx');
    expect(nameOfTheOtherSide('office'), 'office');
  });

  test('direction control: no window was forgotten', () {
    String read(FileSystemEntity f) => (f as File).readAsStringSync();
    int count(String text, String what) => what.allMatches(text).length;
    final main = read(File('lib/main.dart'));
    expect(count(main, ' GetMaterialApp('), 2);
    expect(count(main, 'directionOfTexts()'), 2);
    var edges = 0;
    for (final f in Directory('lib').listSync(recursive: true)) {
      if (!f.path.endsWith('.dart') || f.path.endsWith('common.dart')) continue;
      final text = read(f);
      final found = count(text, 'DragToResizeArea(');
      expect(count(text, 'edgesKeepTheirSides('), found, reason: f.path);
      edges += found;
    }
    expect(edges, 7);
    for (final page in ['remote_page', 'view_camera_page']) {
      final text = read(File('lib/desktop/pages/$page.dart'));
      expect(count(text, 'return alwaysLeftToRight(Stack('), 1, reason: page);
    }
    for (final (page, what) in [
      ('remote_tab_page', 'fingerprintLines(fingerprint)'),
      ('view_camera_tab_page', 'fingerprintLines(fingerprint)'),
      ('desktop_setting_page', 'fingerprintWithLabel('),
      ('server_page', 'nameOfTheOtherSide(client.name)'),
      ('server_page', r'keepOrder("(${client.peerId})")'),
    ]) {
      final text = read(File('lib/desktop/pages/$page.dart'));
      expect(count(text, what), 1, reason: page);
    }
  });
}
