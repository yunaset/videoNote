import * as Icons from '@lobehub/icons';

interface AILogoProps {
    name: string;               // 图标名称（区分大小写！如 OpenAI、DeepSeek）
    style?: 'Color' | 'Text' | 'Outlined' | 'Glyph';
    size?: number;
}

// 已知的图标映射
const KNOWN_ICONS: Record<string, string> = {
    'OpenAI': 'OpenAI',
    'DeepSeek': 'DeepSeek',
    'Qwen': 'TongyiQianwen',
    'Claude': 'Anthropic',
    'Gemini': 'GoogleGemini',
    'Groq': 'Groq',
    'Ollama': 'Ollama',
    'MiniMax': 'OpenAI',  // MiniMax 使用 OpenAI 图标作为回退
    'custom': 'Bot',
};

const AILogo = ({ name, style = 'Color', size = 24 }: AILogoProps) => {
    // 尝试从已知映射中获取正确的图标名称
    const iconName = KNOWN_ICONS[name] || name;
    const Icon = Icons[iconName as keyof typeof Icons];

    if (!Icon) {
        console.warn(`⚠️ 图标组件不存在: ${name}，使用默认图标`);
        return <Icons.Bot size={size} />;
    }

    const Variant = Icon[style as keyof typeof Icon];
    if (!Variant) {
        return <Icon size={size} />;
    }

    return <Variant size={size} />;
};

export default AILogo;