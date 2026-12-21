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
      url "https://github.com/lucash-org/lucash/releases/download/v0.5.1/lucash-aarch64-apple-darwin.tar.gz"
      sha256 "473dc35e151f2d3714bbaf8cd4d2b81a12828a3880ecb08de48f9a0e1d689dd3"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.5.1/lucash-x86_64-apple-darwin.tar.gz"
      sha256 "0920093907e50e6def2777e8add1a4f2b9ffe6506339b79672f96b918426e946"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/lucash-org/lucash/releases/download/v0.5.1/lucash-aarch64-unknown-linux-gnu.tar.gz"
      sha256 "59ea7aacc7162da1eb70c87b1995e6290957db4cc2896a4f9a35c7a44d5aa6c9"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.5.1/lucash-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "bb723a62a0925dcdc4ad5a7c23ad6818101690004835e1191841154be6f0dd5c"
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
