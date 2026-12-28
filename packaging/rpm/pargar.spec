Name:           pargar
Version:        %{?pargar_version}%{!?pargar_version:0.1.2}
Release:        1%{?dist}
Summary:        Options calculator and trade journal for the Tehran Stock Exchange
License:        GPL-3.0-or-later
URL:            https://github.com/Arian-Rostaei/Pargar
Source0:        pargar-%{version}.tar.gz
BuildArch:      noarch
Requires:       python3 >= 3.10
Requires:       python3-gobject
Requires:       gtk4 >= 4.14
Requires:       libadwaita >= 1.5

%description
Offline tool for Iranian stock options: Black-Scholes price, Greeks,
implied volatility, strategy payoff chart, seller margin, fees and a
trade journal with realized profit after fees. Persian interface.

%prep
%autosetup -n pargar-%{version}

%build

%install
sh packaging/install-tree.sh %{buildroot} %{_prefix}
rm -rf %{buildroot}%{_datadir}/licenses/pargar

%files
%license LICENSE
%{_bindir}/pargar
%{_datadir}/pargar/
%{_datadir}/applications/io.github.Arian_Rostaei.Pargar.desktop
%{_datadir}/metainfo/io.github.Arian_Rostaei.Pargar.metainfo.xml
%{_datadir}/icons/hicolor/scalable/apps/io.github.Arian_Rostaei.Pargar.svg

%changelog
* Mon Dec 28 2026 Arian Rostaei <Arian-Rostaei@users.noreply.github.com> - 0.1.2-1
- Packages for Fedora, Debian and Arch
