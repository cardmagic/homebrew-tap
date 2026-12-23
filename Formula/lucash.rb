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
      url "https://github.com/lucash-org/lucash/releases/download/v0.8.0/lucash-aarch64-apple-darwin.tar.gz"
      sha256 "e209eec888bfa58309698ad71871fb907364d9329182a716dbf1e07eeae725c1"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.8.0/lucash-x86_64-apple-darwin.tar.gz"
      sha256 "db8af82f4a165d1d55dd61b5fb05caaf2d5ef481e23e3a92e6e4f983e3a61102"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/lucash-org/lucash/releases/download/v0.8.0/lucash-aarch64-unknown-linux-gnu.tar.gz"
      sha256 "5c0e9ac93ce1e56edf27783933dcf8bc8a49dd70d6fa202d2a7213c84ae6377c"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.8.0/lucash-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "cd224f538d387dc879f7bb1b88335327db73b8104070ee21ffff99f7964492b3"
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
