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
      url "https://github.com/cardmagic/lucash/releases/download/v0.4.0/lucash-aarch64-apple-darwin.tar.gz"
      sha256 "856993be90d2fd54fca3fb9ede53ec85776f981dd209f2b381bf35f93fa914e9"
    end
    on_intel do
      url "https://github.com/cardmagic/lucash/releases/download/v0.4.0/lucash-x86_64-apple-darwin.tar.gz"
      sha256 "2c4297b102ba66aadca73f9791b4c8740f8174a9a030992faab5af649825645f"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/cardmagic/lucash/releases/download/v0.4.0/lucash-aarch64-unknown-linux-gnu.tar.gz"
      sha256 "aa7f68b3fe88731157103027d030923c9975853beaac22bf19c0d85904a71d8c"
    end
    on_intel do
      url "https://github.com/cardmagic/lucash/releases/download/v0.4.0/lucash-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "7fc63eef3e40e665f4a30d1bde58db7425271f447b34d37d0dd720a29916bd12"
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
