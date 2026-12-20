class Lucash < Formula
  desc "Regular old bash shell with modern gradual typing"
  homepage "https://github.com/lucash-org/lucash"
  license "MIT"

  head do
    url "https://github.com/lucash-org/lucash.git", branch: "main"
    depends_on "rust" => :build
  end

  on_macos do
    on_arm do
      url "https://github.com/lucash-org/lucash/releases/download/v0.5.0/lucash-aarch64-apple-darwin.tar.gz"
      sha256 "890a74aad4cbc1a3590b519d57b142b2f7c75b2b44c35029f6dab2bb35f7ae62"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.5.0/lucash-x86_64-apple-darwin.tar.gz"
      sha256 "8828160268f0dc8f3c74aaae5dc77b20633ff1ced2880df33a4423f2f2b162bf"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/lucash-org/lucash/releases/download/v0.5.0/lucash-aarch64-unknown-linux-gnu.tar.gz"
      sha256 "ec2bb6cb4ccbe8969e48d12b3cad788ba6e6f336f2b1894d31dc1fe50736f40b"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.5.0/lucash-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "264c039156fd46a757c4c9fe8f5baa4ec2032e6ef3bc6aca17beec5c84b9abc8"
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

    (testpath/"hosts.lsh").write <<~EOS
      const hosts = ["web1", "db1"]
      const web = hosts.filter(h => h.startsWith("web")).join(",")
      if (web.length > 0) {
        echo "$web"
      }
    EOS
    assert_equal "web1\n", shell_output("#{bin}/lucash hosts.lsh")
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
