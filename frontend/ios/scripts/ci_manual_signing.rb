# CI only: switch the Runner + FafoTimer Release configs to manual App Store
# signing with the profiles made by asc_signing_setup.py. The committed project
# stays on Automatic signing for local development.
#   ruby ios/scripts/ci_manual_signing.rb <TEAM_ID>
require 'xcodeproj'

team = ARGV[0] or abort 'usage: ci_manual_signing.rb TEAM_ID'
project = Xcodeproj::Project.open(File.expand_path('../Runner.xcodeproj', __dir__))
%w[Runner FafoTimer].each do |name|
  target = project.targets.find { |t| t.name == name } or abort "target #{name} not found"
  s = target.build_configurations.find { |c| c.name == 'Release' }.build_settings
  s['CODE_SIGN_STYLE'] = 'Manual'
  s['DEVELOPMENT_TEAM'] = team
  s['CODE_SIGN_IDENTITY'] = 'Apple Distribution'
  s['CODE_SIGN_IDENTITY[sdk=iphoneos*]'] = 'Apple Distribution'
  s['PROVISIONING_PROFILE_SPECIFIER'] = "#{name} App Store CI"
end
project.save
puts 'Release signing set to manual (Apple Distribution).'
