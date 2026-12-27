import { theme, type ThemeConfig } from 'antd'
import { pqiTokens } from './tokens'

export const pqiAntTheme: ThemeConfig = {
  algorithm: theme.defaultAlgorithm,
  token: {
    colorPrimary: pqiTokens.colors.primary,
    colorSuccess: pqiTokens.colors.success,
    colorWarning: pqiTokens.colors.warning,
    colorError: pqiTokens.colors.error,
    colorBgBase: pqiTokens.colors.pageBackground,
    colorBgContainer: pqiTokens.colors.surface,
    colorText: pqiTokens.colors.text,
    colorTextSecondary: pqiTokens.colors.textSecondary,
    colorBorder: pqiTokens.colors.border,
    fontFamily: pqiTokens.typography.fontFamily,
    fontSize: pqiTokens.typography.fontSize,
    borderRadius: pqiTokens.borderRadius.medium,
  },
  components: {
    Layout: {
      bodyBg: pqiTokens.colors.pageBackground,
      headerBg: pqiTokens.colors.surface,
      siderBg: pqiTokens.colors.surface,
      triggerBg: pqiTokens.colors.surface,
    },
    Menu: {
      itemBorderRadius: pqiTokens.borderRadius.small,
      itemHoverBg: pqiTokens.colors.primarySoft,
      itemSelectedBg: pqiTokens.colors.primarySoft,
      itemSelectedColor: pqiTokens.colors.primary,
    },
    Card: {
      borderRadiusLG: pqiTokens.borderRadius.medium,
    },
  },
}
