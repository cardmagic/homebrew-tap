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
      url "https://github.com/lucash-org/lucash/releases/download/v0.9.0/lucash-aarch64-apple-darwin.tar.gz"
      sha256 "893a9f8f4527c90ccd320d3d9bc8c117578c5bab5feee7ffd0c5c81ed5f515f1"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.9.0/lucash-x86_64-apple-darwin.tar.gz"
      sha256 "4a3141be8c6b26bd5c02aeed27bcb7472211e713c0be3aa8069690db6cb2c812"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/lucash-org/lucash/releases/download/v0.9.0/lucash-aarch64-unknown-linux-gnu.tar.gz"
      sha256 "fae0edcaf22ff0935eb9d57e8601761995426e49ecbc81e85c72042fd18bddca"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.9.0/lucash-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "2e30d20ec4a66cfcf241b2a528c5cfaee74bb2c55a00f38bcc2deeae4f5ccb28"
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
