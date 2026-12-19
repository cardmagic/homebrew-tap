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
      url "https://github.com/cardmagic/lucash/releases/download/v0.2.0/lucash-aarch64-apple-darwin.tar.gz"
      sha256 "53be41fe9690e4f9a5e75df99293f20a8ab7f6e4d7125c0907a5e4a6986d8452"
    end
    on_intel do
      url "https://github.com/cardmagic/lucash/releases/download/v0.2.0/lucash-x86_64-apple-darwin.tar.gz"
      sha256 "88d527104a811384272e5bad130f885f8a9587b8cea9862b14617d0b609b5b0a"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/cardmagic/lucash/releases/download/v0.2.0/lucash-aarch64-unknown-linux-gnu.tar.gz"
      sha256 "58a14b9d1f067763cde528b81f0f2ccc7ef5fb776e3b3730cd61def3f932f9b1"
    end
    on_intel do
      url "https://github.com/cardmagic/lucash/releases/download/v0.2.0/lucash-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "06e1239c24c20eb84ae3ec7be2baa42be57c306429de5be7f18daa4400230aba"
    end
  end

  def install
    if build.head?
      system "cargo", "install", *std_cargo_args(path: "lucash/lucash-shell")
      system "cargo", "install", *std_cargo_args(path: "lucash/lsc")
    else
      bin.install "lucash", "lsc"
    end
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
