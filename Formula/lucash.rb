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
      url "https://github.com/cardmagic/lucash/releases/download/v0.3.0/lucash-aarch64-apple-darwin.tar.gz"
      sha256 "ade03fb8f719f2d66314268da7ca48d7135cf7275b85e3a3d195bfa426c4e257"
    end
    on_intel do
      url "https://github.com/cardmagic/lucash/releases/download/v0.3.0/lucash-x86_64-apple-darwin.tar.gz"
      sha256 "4b8b9d29b83752e002cc5d46366192e3dcbabf8be901696e69baf5be2b5d77d2"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/cardmagic/lucash/releases/download/v0.3.0/lucash-aarch64-unknown-linux-gnu.tar.gz"
      sha256 "335ff58ca2705913bf0d2e4e7f0a36cd98aa04c8f0562540708ffc8a36b6aad8"
    end
    on_intel do
      url "https://github.com/cardmagic/lucash/releases/download/v0.3.0/lucash-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "10a38687d6b4d42b4d2df8630553157c654898841349158a18fed8209b4ca900"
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
