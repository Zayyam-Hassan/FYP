import React, { useState } from 'react';
import { View, Text, ScrollView, KeyboardAvoidingView, Platform, TouchableOpacity, Image, Alert } from 'react-native';
import { useRouter } from 'expo-router';
import { SafeAreaView } from 'react-native-safe-area-context';
import Button from '@/components/Button';
import Input from '@/components/Input';
import { images } from '@/constants/images';

export default function SignupScreen() {
  const router = useRouter();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [errors, setErrors] = useState<{
    name?: string;
    email?: string;
    password?: string;
    confirmPassword?: string;
  }>({});
  const [loading, setLoading] = useState(false);

  const validateEmail = (email: string) => {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return emailRegex.test(email);
  };

  const handleSignup = async () => {
    const newErrors: {
      name?: string;
      email?: string;
      password?: string;
      confirmPassword?: string;
    } = {};

    if (!name.trim()) {
      newErrors.name = 'Name is required';
    }

    if (!email) {
      newErrors.email = 'Email is required';
    } else if (!validateEmail(email)) {
      newErrors.email = 'Please enter a valid email';
    }

    if (!password) {
      newErrors.password = 'Password is required';
    } else if (password.length < 6) {
      newErrors.password = 'Password must be at least 6 characters';
    }

    if (!confirmPassword) {
      newErrors.confirmPassword = 'Please confirm your password';
    } else if (password !== confirmPassword) {
      newErrors.confirmPassword = 'Passwords do not match';
    }

    if (Object.keys(newErrors).length > 0) {
      setErrors(newErrors);
      return;
    }

    setErrors({});
    setLoading(true);

    try {
      console.log('Starting signup process...');
      const { authService } = await import('@/services/auth');
      
      console.log('Calling authService.signup with:', { username: name, email, role: 'patient' });
      const signupResponse = await authService.signup({
        username: name,
        email: email,
        password: password,
        role: 'patient', // Default role, can be changed
      });
      console.log('Signup successful:', signupResponse);
      
      // Auto-login after signup
      console.log('Auto-logging in after signup...');
      const loginResponse = await authService.login({
        username: email,
        password: password,
      });
      console.log('Login response received');
      
      // Verify token was stored
      if (loginResponse.access_token) {
        console.log('Token received, getting user info...');
        await authService.getCurrentUser();
        console.log('Signup complete, navigating to home');
        Alert.alert('Success', 'Account created successfully!');
        router.replace('/(tabs)');
      } else {
        throw new Error('Failed to login after signup');
      }
    } catch (error: any) {
      console.error('Signup error:', error);
      console.error('Error details:', {
        message: error.message,
        detail: error.detail,
        status: error.status,
      });
      Alert.alert(
        'Signup Failed',
        error.message || error.detail || 'Failed to create account. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <SafeAreaView className="flex-1 bg-background">
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
        className="flex-1"
      >
        <ScrollView
          contentContainerStyle={{ flexGrow: 1 }}
          keyboardShouldPersistTaps="handled"
        >
          <View className="flex-1 px-6 py-8 justify-center">
            <View className="items-center mb-8">
              <Image
                source={images.healthsageLogo}
                className="w-32 h-32 mb-6"
                resizeMode="contain"
              />
              <Text className="text-3xl font-bold text-text mb-2">
                Create Account
              </Text>
              <Text className="text-base text-text-secondary text-center">
                Sign up to get started with HealthSage
              </Text>
            </View>

            <View className="mb-6">
              <Input
                type="text"
                label="Full Name"
                placeholder="Enter your full name"
                value={name}
                onChangeText={setName}
                error={errors.name}
                required
              />

              <Input
                type="email"
                label="Email"
                placeholder="Enter your email"
                value={email}
                onChangeText={setEmail}
                error={errors.email}
                required
              />

              <Input
                type="password"
                label="Password"
                placeholder="Create a password"
                value={password}
                onChangeText={setPassword}
                error={errors.password}
                required
                helperText="Must be at least 6 characters"
              />

              <Input
                type="password"
                label="Confirm Password"
                placeholder="Confirm your password"
                value={confirmPassword}
                onChangeText={setConfirmPassword}
                error={errors.confirmPassword}
                required
              />
            </View>

            <Button
              onPress={handleSignup}
              loading={loading}
              fullWidth
              className="mb-4"
            >
              Sign Up
            </Button>

            <View className="flex-row justify-center items-center mt-4">
              <Text className="text-sm text-text-secondary">
                Already have an account?{' '}
              </Text>
              <TouchableOpacity onPress={() => router.back()}>
                <Text className="text-sm text-primary font-semibold">
                  Sign In
                </Text>
              </TouchableOpacity>
            </View>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

