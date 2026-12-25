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
      url "https://github.com/lucash-org/lucash/releases/download/v0.10.0/lucash-aarch64-apple-darwin.tar.gz"
      sha256 "f9505e7cfb2880230eedce5313d51422be8d5719b3b943d09cca4e5545d6f177"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.10.0/lucash-x86_64-apple-darwin.tar.gz"
      sha256 "d517727eeb532b52fc237f7071edd2b648f8c75e82b93dd477d720a16514885b"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/lucash-org/lucash/releases/download/v0.10.0/lucash-aarch64-unknown-linux-gnu.tar.gz"
      sha256 "817a8a9d96ada46adf3cde0d06a287e95f0df79b5f32009251f58d6c936b009e"
    end
    on_intel do
      url "https://github.com/lucash-org/lucash/releases/download/v0.10.0/lucash-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "ea172233b50afd3f9280967448e6a2554368232db19f0707ba586d403b1870b1"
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
