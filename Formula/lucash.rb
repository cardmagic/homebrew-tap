class Lucash < Formula
  desc "Regular old bash shell with modern progressive typing"
  homepage "https://github.com/cardmagic/lucash"
  url "https://github.com/cardmagic/lucash/archive/refs/tags/v0.1.0.tar.gz"
  sha256 "51945d2d4cb517d02ea67e4e36e335f18608d9aebfae1bc6ea1e6b041f752963"
  license "MIT"
  head "https://github.com/cardmagic/lucash.git", branch: "main"

  depends_on "rust" => :build

  def install
    system "cargo", "install", *std_cargo_args(path: "lucash/lucash-shell")
    system "cargo", "install", *std_cargo_args(path: "lucash/lsc")
  end

  test do
    assert_equal "hello\n", shell_output("#{bin}/lucash -c 'echo hello'")
    (testpath/"port.lsh").write <<~EOS
      const port: number = 8080
      echo "$port"
    EOS
    assert_equal "8080\n", shell_output("#{bin}/lucash port.lsh")

    (testpath/"deploy.lsh").write <<~EOS
      # typed: strict
      function wait_for(seconds: number) {
        sleep "$seconds"
      }
      wait_for soon
    EOS
    assert_match "must be a number", shell_output("#{bin}/lsc deploy.lsh 2>&1", 1)
  end
end
