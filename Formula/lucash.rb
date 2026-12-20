class Lucash < Formula
  desc "Regular old bash shell with modern progressive typing"
  homepage "https://github.com/cardmagic/lucash"
  license "MIT"

  head do
    url "https://github.com/cardmagic/lucash.git", branch: "main"
    depends_on "rust" => :build
  end

  on_macos do
    on_arm do
      url "https://github.com/cardmagic/lucash/releases/download/v0.3.1/lucash-aarch64-apple-darwin.tar.gz"
      sha256 "db4efce65c4d2bed61a8d62fd695d492a895ea5a65f4e7bc9d62f7a8ba2bfc8d"
    end
    on_intel do
      url "https://github.com/cardmagic/lucash/releases/download/v0.3.1/lucash-x86_64-apple-darwin.tar.gz"
      sha256 "7aae873e7d5803db9f3c6e3157ee7c9619a9d63a47ace68b8803d7f210728fb7"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/cardmagic/lucash/releases/download/v0.3.1/lucash-aarch64-unknown-linux-gnu.tar.gz"
      sha256 "72b897fad10fda10e9adac63a0eb4aca1e4d37ef0801a371d5150384ec674716"
    end
    on_intel do
      url "https://github.com/cardmagic/lucash/releases/download/v0.3.1/lucash-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "49342117a38b4454954ce43aed6a9cae3bf4369a428b5db5e403205fa46a84fd"
    end
  end

  def install
    if build.head?
      system "cargo", "install", *std_cargo_args(path: "lucash/lucash-shell")
      system "cargo", "install", *std_cargo_args(path: "lucash/lsc")
    else
      bin.install "lucash", "lsc"
    end
    bin.install_symlink "lucash" => "lv"
    bin.install_symlink "lucash" => "lvx"
  end

  test do
    assert_equal "hello\n", shell_output("#{bin}/lucash -c 'echo hello'")
    assert_match(/^lucash \d+\.\d+\.\d+/, shell_output("#{bin}/lucash --version"))
    assert_match(/^lsc \d+\.\d+\.\d+/, shell_output("#{bin}/lsc --version"))

    (testpath/"port.lsh").write <<~EOS
      const port: number = 8080
      echo "$port"
    EOS
    assert_equal "8080\n", shell_output("#{bin}/lucash port.lsh")
    assert_equal "8080\n", shell_output("#{bin}/lv run port.lsh")
    assert_match "usage: lv", shell_output("#{bin}/lv 2>&1", 2)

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
