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
      url "https://github.com/lucash-org/lucash/releases/download/v0.11.0/lucash-aarch64-apple-darwin.tar.gz"
      sha256 "5d0f506d2ba6523b21c66f334b3aefea4c922be83c06b92a469622d52b8b88bd"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.11.0/lucash-x86_64-apple-darwin.tar.gz"
      sha256 "184cf6a06a0baa45c798d933b844c48b52ee9548770a50c6ce37390ceeec4c52"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/lucash-org/lucash/releases/download/v0.11.0/lucash-aarch64-unknown-linux-gnu.tar.gz"
      sha256 "7f55ef5157618fa9a11d0c4719662aecbbc6ae0492bd23b97823308ecf2fe44e"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.11.0/lucash-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "26b23d6e296370873c6668a499f7fc18cf636156aaf7e4ded7ae52d6c95f3d49"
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
