import React from 'react';
import { View, ScrollView, Text, TouchableOpacity } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import Avatar from '@/components/Avatar';
import Card from '@/components/Card';
import Button from '@/components/Button';
import Badge from '@/components/Badge';

export default function ProfileScreen() {
  const router = useRouter();

  const menuSections = [
    {
      id: 'account',
      title: 'Account',
      items: [
        { id: '1', title: 'Edit Profile', icon: '👤', route: '/settings/edit-profile' },
        { id: '2', title: 'Change Password', icon: '🔑', route: '/settings/change-password' },
        { id: '3', title: 'Notifications', icon: '🔔', route: '/notifications', badge: 3 },
      ],
    },
    {
      id: 'services',
      title: 'Services',
      items: [
        { id: '4', title: 'Appointments', icon: '📅', route: '/appointments' },
        { id: '5', title: 'Reports', icon: '📄', route: '/reports' },
      ],
    },
    {
      id: 'support',
      title: 'Support & Legal',
      items: [
        { id: '6', title: 'Help & Support', icon: '❓', route: '/help-support' },
        { id: '7', title: 'Privacy Policy', icon: '🔒', route: '/settings/privacy' },
        { id: '8', title: 'About', icon: 'ℹ️', route: '/settings/about' },
        { id: '9', title: 'Settings', icon: '⚙️', route: '/settings' },
      ],
    },
  ];

  const handleLogout = () => {
    // Add logout logic here
    router.replace('/(auth)/login');
  };

  return (
    <SafeAreaView className="flex-1 bg-background" edges={['top']}>
      <ScrollView
        showsVerticalScrollIndicator={false}
        contentContainerStyle={{ paddingBottom: 100 }}
      >
        {/* Profile Header */}
        <View className="px-6 pt-6 pb-8 bg-gradient-to-b from-primary/10 to-background">
          <View className="items-center mb-6">
            <Avatar
              size="xl"
              name="John Doe"
              className="mb-4 shadow-md"
            />
            <Text className="text-2xl font-bold text-text mb-1">
              John Doe
            </Text>
            <Text className="text-base text-text-secondary mb-2">
              john.doe@example.com
            </Text>
            <Text className="text-sm text-text-tertiary mb-4">
              Member since January 2024
            </Text>
            <Button
              variant="outline"
              size="sm"
              onPress={() => router.push('/settings/edit-profile' as any)}
            >
              Edit Profile
            </Button>
          </View>
        </View>

        {/* Menu Sections */}
        <View className="px-6 mt-4">
          {menuSections.map((section) => (
            <View key={section.id} className="mb-6">
              <Text className="text-sm font-semibold text-text-secondary mb-3 px-2">
                {section.title}
              </Text>
              <Card className="p-0 overflow-hidden">
                {section.items.map((item, index) => (
                  <TouchableOpacity
                    key={item.id}
                    onPress={() => router.push(item.route as any)}
                    className={`px-4 py-4 flex-row items-center ${
                      index !== section.items.length - 1 ? 'border-b border-border' : ''
                    }`}
                  >
                    <Text className="text-2xl mr-4">{item.icon}</Text>
                    <Text className="text-base font-medium text-text flex-1">
                      {item.title}
                    </Text>
                    {item.badge && (
                      <Badge variant="primary" size="sm" className="mr-2">
                        {item.badge}
                      </Badge>
                    )}
                    <Text className="text-text-tertiary text-lg">›</Text>
                  </TouchableOpacity>
                ))}
              </Card>
            </View>
          ))}
        </View>

        {/* Logout Button */}
        <View className="px-6 mt-4 mb-6">
          <TouchableOpacity
            onPress={handleLogout}
            className="w-full border-2 border-error rounded-lg px-6 py-4 items-center justify-center bg-error/5"
          >
            <Text className="text-error font-semibold text-base">Logout</Text>
          </TouchableOpacity>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}
