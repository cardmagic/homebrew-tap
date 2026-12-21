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
      url "https://github.com/lucash-org/lucash/releases/download/v0.6.0/lucash-aarch64-apple-darwin.tar.gz"
      sha256 "1b9b4430c61cafc8e405e5f42d3b50e29f5924cf6a40c64300c8a7d8270e7e56"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.6.0/lucash-x86_64-apple-darwin.tar.gz"
      sha256 "1b818652b9e1e69a72ee4c522dcd8f35e305a542e1554e1a3f2fc78ebdfd3430"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/lucash-org/lucash/releases/download/v0.6.0/lucash-aarch64-unknown-linux-gnu.tar.gz"
      sha256 "25ba4df6892c83070704a74e9ff04fb084fb1de7cb42b97a2c61b9d3e18cc81b"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.6.0/lucash-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "90ed3fb00f5775964bc7d40fda0c4f4ce7ab829cfec33025f5c8fba3f1056a0f"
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
