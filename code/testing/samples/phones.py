"""Kotlin, Swift and Dart."""

# fmt: off
PHONES = {
    "a.kt": ("""/** Formats money. */
fun formatPrice(amount: Double): String { return amount.toString() }
class Cart {
  private fun secret() = 1
  // adds an item
  fun add(item: String): Boolean { return true }
}
""", [("function", "formatPrice", None, True, 2, 2, "Formats money."), ("class", "Cart", None, True, 3, 7, ""),
      ("method", "secret", "Cart", False, 4, 4, ""), ("method", "add", "Cart", True, 6, 6, "adds an item")]),
    "a.swift": ("""/// Formats money.
public func formatPrice(_ a: Double) -> String { return "" }
struct CartView: View {
  private func load() async { }
}
""", [("function", "formatPrice", None, True, 2, 2, "Formats money."), ("class", "CartView", None, True, 3, 5, ""),
      ("method", "load", "CartView", False, 4, 4, "")]),
    "a.dart": ("""/// Formats money.
String formatPrice(double a) {
  return "";
}
class CartWidget extends StatelessWidget {
  @override
  Widget build(BuildContext c) {
    return Text("x");
  }
  void _hide() {}
}
""", [("function", "formatPrice", None, True, 2, 4, "Formats money."), ("class", "CartWidget", None, True, 5, 11, ""),
      ("method", "build", "CartWidget", True, 7, 9, ""), ("method", "_hide", "CartWidget", False, 10, 10, "")]),
}
