"""PHP, Ruby, Rust and C#."""

# fmt: off
WEB = {
    "a.php": ("""<?php
/** Formats money. */
function format_price($a) { return "$a"; }
class Cart {
  private function s() {}
}
""", [("function", "format_price", None, True, 3, 3, "Formats money."), ("class", "Cart", None, True, 4, 6, ""),
      ("method", "s", "Cart", False, 5, 5, "")]),
    "a.rb": ("""# Formats money.
def format_price(a)
  a.to_s
end
module Shop
  def self.build; end
end
""", [("function", "format_price", None, True, 2, 4, "Formats money."), ("class", "Shop", None, True, 5, 7, ""),
      ("method", "build", "Shop", True, 6, 6, "")]),
    "a.rs": ("""/// Formats money.
#[inline]
pub fn format_price(a: f64) -> String { a.to_string() }
pub struct Cart { id: u32 }
impl Cart {
    fn secret(&self) {}
}
""", [("function", "format_price", None, True, 3, 3, "Formats money."), ("class", "Cart", None, True, 4, 4, ""),
      ("method", "secret", "Cart", False, 6, 6, "")]),
    "a.cs": ("""namespace Shop {
  /// <summary>Holds items.</summary>
  public class Cart {
    private bool Add(int x) { return true; }
  }
}
""", [("class", "Cart", None, True, 3, 5, "Holds items."), ("method", "Add", "Cart", False, 4, 4, "")]),
}
